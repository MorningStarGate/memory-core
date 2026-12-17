"""Operaciones sobre una única transacción, sin confirmaciones intermedias."""
from sqlite3 import Connection
from uuid import uuid4

from ..domain.audit import AuditEvent
from ..domain.records import Conversation, Draft, Message
from ..domain.errors import CoreError, ErrorCode as E
from ..domain.review import Memory, Revision
from ..formats.context import FORMAT as CONTEXT_FORMAT
from ..formats.review import FORMAT
from .schema import metadata, historical


class Repository:
    def __init__(self, db: Connection, wid: str):
        self.db = db
        self.wid = wid

    def conversations(self):
        rows = self.db.execute("SELECT * FROM conversations ORDER BY rowid")
        return tuple(Conversation(*r) for r in rows)

    def has_conversation(self, key):
        return self.db.execute("SELECT 1 FROM conversations WHERE conversation_id=? AND workspace_id=?",
                               (key, self.wid)).fetchone() is not None

    def next_position(self, key):
        return self.db.execute("SELECT coalesce(max(position),0)+1 FROM messages WHERE conversation_id=?",
                               (key,)).fetchone()[0]

    def message(self, key):
        row = self.db.execute("SELECT * FROM messages WHERE message_id=?", (key,)).fetchone()
        return Message(self.wid, *row) if row else None

    def messages(self, key):
        rows = self.db.execute("SELECT * FROM messages WHERE conversation_id=? ORDER BY position", (key,))
        return tuple(Message(self.wid, *r) for r in rows)

    def sources(self, revision):
        rows = self.db.execute(
            "SELECT m.* FROM memory_sources s JOIN messages m USING(message_id) "
            "WHERE s.revision_id=? ORDER BY s.source_position", (revision,))
        return tuple(Message(self.wid, *r) for r in rows)

    def audit_page(self, after, limit, operation):
        rows = self.db.execute(
            "SELECT * FROM audit_events WHERE entity_ref=? AND audit_sequence>? "
            "AND (? IS NULL OR operation_type=?) ORDER BY audit_sequence LIMIT ?",
            (self.wid, after, operation, operation, limit))
        return tuple(AuditEvent(*row) for row in rows)

    def _audit(self, operation, stamp, **ids):
        operation_id = str(uuid4())
        self.db.execute(
            "INSERT INTO audit_events(operation_id,operation_type,entity_ref,outcome,metadata,occurred_at) "
            "VALUES(?,?,?,'SUCCESS',?,?)",
            (operation_id, operation, self.wid, metadata(**ids), stamp))
        return operation_id

    def add_conversation(self, item: Conversation):
        self.db.execute("INSERT INTO conversations VALUES (?,?,?,?)",
                        (item.conversation_id, self.wid, item.title, item.created_at))
        self._audit("CONVERSATION_CREATED", item.created_at, conversation_id=item.conversation_id)

    def add_message(self, item: Message):
        self.db.execute("INSERT INTO messages VALUES (?,?,?,?,?,?)",
                        (item.message_id, item.conversation_id, item.position,
                         item.role, item.content, item.created_at))
        self._audit("MESSAGE_APPENDED", item.created_at, conversation_id=item.conversation_id,
                    message_id=item.message_id)

    def add_draft(self, item: Draft):
        self.db.execute("INSERT INTO memories VALUES (?,?,?,NULL)",
                        (item.memory_id, self.wid, item.created_at))
        self.db.execute("INSERT INTO memory_revisions VALUES (?,?,1,NULL,?,?)",
                        (item.revision_id, item.memory_id, item.text, item.created_at))
        self.db.executemany("INSERT INTO memory_sources VALUES (?,?,?)",
                            ((item.revision_id, r.message_id, n) for n, r in enumerate(item.sources, 1)))
        self._audit("DRAFT_CREATED", item.created_at, memory_id=item.memory_id,
                    revision_id=item.revision_id, message_ids=[r.message_id for r in item.sources])

    def _latest(self, rid):
        row = self.db.execute("SELECT event_sequence,event_type FROM availability_events "
                              "WHERE revision_id=? ORDER BY event_sequence DESC LIMIT 1", (rid,)).fetchone()
        if row is None:
            return None, None
        return row[0], {"ACTIVATED": "ACTIVE", "RESTORED": "ACTIVE"}.get(row[1], row[1])

    def memory(self, mid):
        row = self.db.execute("SELECT current_revision_id FROM memories WHERE memory_id=? "
                              "AND workspace_id=?", (mid, self.wid)).fetchone()
        if row is None:
            raise CoreError(E.REVISION_CONFLICT)
        return Memory(mid, row[0], *self._latest(row[0]))

    def revision(self, rid):
        row = self.db.execute(
            "SELECT r.memory_id,r.revision_number,r.base_revision_id,r.text,d.decision "
            "FROM memory_revisions r LEFT JOIN review_decisions d USING(revision_id) "
            "WHERE r.revision_id=?", (rid,)).fetchone()
        if not row:
            raise CoreError(E.REVISION_CONFLICT)
        mid, n, base, body, decision = row
        current = self.memory(mid).current_revision_id
        generation, status = self._latest(rid)
        active = current == rid
        return Revision(mid, rid, n, base, body, tuple(m.ref for m in self.sources(rid)),
                        decision or "DRAFT", status, generation, active,
                        decision is None and base != current,
                        active and decision == "CONFIRMED" and status == "ACTIVE")

    def revisions(self, mid):
        self.memory(mid)
        rows = self.db.execute("SELECT revision_id FROM memory_revisions WHERE memory_id=? "
                               "ORDER BY revision_number", (mid,))
        return tuple(self.revision(row[0]) for row in rows)

    def propose(self, current, rid, text, refs, stamp):
        mid = current.memory_id
        n = self.db.execute("SELECT max(revision_number)+1 FROM memory_revisions "
                            "WHERE memory_id=?", (mid,)).fetchone()[0]
        self.db.execute("INSERT INTO memory_revisions VALUES (?,?,?,?,?,?)",
                        (rid, mid, n, current.current_revision_id, text, stamp))
        self.db.executemany("INSERT INTO memory_sources VALUES (?,?,?)",
                            ((rid, ref.message_id, i) for i, ref in enumerate(refs, 1)))
        self._audit("DRAFT_CREATED", stamp, memory_id=mid, revision_id=rid,
                    message_ids=[ref.message_id for ref in refs])
        return self.revision(rid)

    def _event(self, rid, action, stamp, replacement=None):
        self.db.execute("INSERT INTO availability_events VALUES (NULL,?,?,?,?)",
                        (rid, action, replacement, stamp))

    def change(self, rid, action, stamp):
        self._event(rid, action, stamp)
        self._audit(action, stamp, revision_id=rid)

    def decide(self, doc, current, intent, stamp):
        rid, old = doc.revision_id, current.current_revision_id
        decision = {"CONFIRM": "CONFIRMED", "REJECT": "REJECTED"}[doc.decision]
        did = str(uuid4())
        self.db.execute("INSERT INTO review_decisions VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                        (did, rid, decision, doc.operator_ref, doc.presentation_id, FORMAT,
                         doc.sha256, old, current.generation, intent, stamp))
        if decision == "CONFIRMED":
            if old is not None:
                self._event(old, "SUPERSEDED", stamp, rid)
            self._event(rid, "ACTIVATED", stamp)
            updated = self.db.execute("UPDATE memories SET current_revision_id=? "
                                      "WHERE memory_id=? AND current_revision_id IS ?",
                                      (rid, current.memory_id, old))
            if updated.rowcount != 1:
                raise CoreError(E.REVISION_CONFLICT)
        self._audit(decision, stamp, decision_id=did, revision_id=rid)

    def history(self, rid):
        return historical(self.db, self.wid, rid)

    def log_preparation(self, revisions, max_memories, max_bytes, size, stamp):
        refs = [dict(memory_id=r.memory_id, revision_id=r.revision_id, revision=r.revision_number,
                     generation=r.generation) for r in revisions]
        return self._audit("CONTEXT_PREPARED", stamp, format=CONTEXT_FORMAT, revisions=refs,
                    count=len(refs), size_bytes=size, max_memories=max_memories, max_bytes=max_bytes)
