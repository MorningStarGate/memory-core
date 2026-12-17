"""Reconocimiento de esquema 1 y de los estados permitidos hasta 002.5."""
from collections import Counter
from datetime import datetime
import json
from pathlib import Path
from sqlite3 import Connection

from ..domain.entities import Initialization, SCHEMA_VERSION, WorkspaceInfo, check_id, utc_text
from ..domain.records import ROLES, text
from ..formats.review import FORMAT, render
from ..domain.errors import CoreError, ErrorCode as E

APPLICATION_ID = 0x414D4331


def metadata(**ids):
    return json.dumps(ids, separators=(",", ":"), sort_keys=True)


def require(ok):
    if not ok:
        raise CoreError(E.INTEGRITY_FAILURE)


def check_time(stamp):
    try:
        require(utc_text(datetime.fromisoformat(stamp)) == stamp)
    except (TypeError, ValueError, OverflowError):
        raise CoreError(E.INTEGRITY_FAILURE) from None


def ddl(name):
    sql = Path(__file__).with_name(name).read_text(encoding="utf-8")
    return [s.strip().removesuffix(";") for s in sql.strip().split("\n\n")]


def initialize(db: Connection, event: Initialization):
    db.execute(f"PRAGMA application_id = {APPLICATION_ID}")
    db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
    for statement in ddl("schema.sql") + ddl("immutable.sql"):
        db.execute(statement)
    info = event.info
    db.execute("INSERT INTO workspace_metadata VALUES (1, ?, ?, ?)",
               (info.workspace_id, info.schema_version, info.created_at))
    db.execute("INSERT INTO audit_events VALUES (?, ?, ?, ?, ?, ?, ?)", event.audit_row())


def guard_legacy_write(db):
    # Protección solo de sesión para el DDL inicial, sin migrarlo.
    if db.execute("SELECT 1 FROM sqlite_schema WHERE type='trigger'").fetchone() is None:
        for statement in ddl("immutable.sql"):
            db.execute(statement.replace("CREATE TRIGGER", "CREATE TEMP TRIGGER", 1))


def expected_events(db, wid):
    for cid, owner, title, stamp in db.execute("SELECT * FROM conversations"):
        check_id(cid)
        require(owner == wid)
        text(title, optional=True)
        check_time(stamp)
        yield "CONVERSATION_CREATED", metadata(conversation_id=cid), stamp
    positions = Counter()
    rows = db.execute("SELECT * FROM messages ORDER BY conversation_id,position")
    for mid, cid, position, role, content, stamp in rows:
        check_id(mid)
        positions[cid] += 1
        require(position == positions[cid] and role in ROLES)
        text(content)
        check_time(stamp)
        yield "MESSAGE_APPENDED", metadata(conversation_id=cid, message_id=mid), stamp

    for rid, mid, _, _, body, created in db.execute("SELECT * FROM memory_revisions"):
        check_id(rid)
        check_time(created)
        text(body)
        links = db.execute("SELECT message_id,source_position FROM memory_sources "
                           "WHERE revision_id=? ORDER BY source_position", (rid,)).fetchall()
        require(links and all(n == pos for n, (_, pos) in enumerate(links, 1)))
        yield "DRAFT_CREATED", metadata(memory_id=mid, revision_id=rid,
                                        message_ids=[mid for mid, _ in links]), created
    for did, rid, decision, stamp in db.execute(
            "SELECT decision_id,revision_id,decision,decided_at FROM review_decisions"):
        check_id(did)
        check_time(stamp)
        historical(db, wid, rid)
        yield decision, metadata(decision_id=did, revision_id=rid), stamp
    for rid, action, stamp in db.execute(
            "SELECT revision_id,event_type,occurred_at FROM availability_events "
            "WHERE event_type IN ('ARCHIVED','RESTORED')"):
        check_time(stamp)
        yield action, metadata(revision_id=rid), stamp


def historical(db, wid, rid):
    row = db.execute(
        "SELECT d.presentation_id,r.memory_id,r.revision_number,r.base_revision_id,"
        "d.observed_current_revision_id,d.observed_generation,d.operator_ref,d.decision,"
        "d.intended_effect,r.text,d.review_format,d.document_sha256 "
        "FROM review_decisions d JOIN memory_revisions r USING(revision_id) "
        "WHERE d.revision_id=?", (rid,)).fetchone()
    if not row:
        raise CoreError(E.REVIEW_REQUIRED)
    pid, mid, n, base, old, gen, operator, decision, intent, body, version, signature = row
    check_id(pid)
    text(operator)
    require(version == FORMAT)
    sources = db.execute("SELECT m.message_id,m.content FROM memory_sources s "
                         "JOIN messages m USING(message_id) WHERE s.revision_id=? "
                         "ORDER BY source_position", (rid,))
    doc = render(pid, wid, mid, rid, n, base, old, gen, operator,
                 "CONFIRM" if decision == "CONFIRMED" else "REJECT", intent, body, sources)
    require(doc.sha256 == signature)
    return doc


def verify_preparation(details, currents, revisions):
    try:
        data = json.loads(details)
    except (ValueError, TypeError):
        raise CoreError(E.INTEGRITY_FAILURE) from None
    require(isinstance(data, dict) and set(data) == {
        "format", "revisions", "count", "size_bytes", "max_memories", "max_bytes"})
    require(data["format"] == "MC-CONTEXT-1" and isinstance(data["revisions"], list))
    require(all(type(data[k]) is int and data[k] >= 0
                for k in ("count", "size_bytes", "max_memories", "max_bytes")))
    require(len(data["revisions"]) == data["count"] <= data["max_memories"])
    require(27 <= data["size_bytes"] <= data["max_bytes"])
    require((data["count"] == 0) == (data["size_bytes"] == 27))
    seen = set()
    for item in data["revisions"]:
        require(isinstance(item, dict) and set(item) == {"revision_id", "memory_id", "revision", "generation"})
        mid, rid = item["memory_id"], item["revision_id"]
        check_id(mid)
        check_id(rid)
        require(mid not in seen and rid in revisions)
        require(type(item["generation"]) is int and type(item["revision"]) is int)
        require(revisions[rid][:2] == (mid, item["revision"]))
        require(currents.get(mid) == (rid, item["generation"], "ACTIVE"))
        seen.add(mid)


def replay(db, wid, events):
    """Contrastar las referencias históricas en el orden de auditoría."""
    currents = {}
    revisions = {row[0]: row[1:] for row in db.execute(
        "SELECT revision_id,memory_id,revision_number,base_revision_id FROM memory_revisions")}
    decisions = {r[0]: r[1:] for r in db.execute(
        "SELECT revision_id,observed_current_revision_id,observed_generation,intended_effect "
        "FROM review_decisions")}
    counts = Counter()
    seen = set()
    flow = []

    def step(rid, action, stamp, replacement=None):
        flow.append((len(flow)+1, rid, action, replacement, stamp))
        return len(flow)

    for _, _, action, _, _, details, stamp in events:
        if action in ("CONVERSATION_CREATED", "MESSAGE_APPENDED"):
            continue
        if action == "CONTEXT_PREPARED":
            verify_preparation(details, currents, revisions)
            continue
        rid = json.loads(details)["revision_id"]
        mid, n, base = revisions[rid]
        current, gen, status = currents.get(mid, (None, None, None))
        if action == "DRAFT_CREATED":
            counts[mid] += 1
            require(n == counts[mid] and base == current)
            seen.add(rid)
            continue
        require(rid in seen)
        if action in ("ARCHIVED", "RESTORED"):
            require(rid == current and (status, action) in
                    (("ACTIVE", "ARCHIVED"), ("ARCHIVED", "RESTORED")))
            currents[mid] = (rid, step(rid, action, stamp), "ACTIVE" if action == "RESTORED" else "ARCHIVED")
            continue
        old, observed, intent = decisions[rid]
        require((old, observed) == (current, gen))
        if action == "REJECTED":
            require(intent == "REJECT_DRAFT")
            continue
        require(action == "CONFIRMED" and base == current)
        require(intent == ("ACTIVATE_INITIAL" if current is None else "REPLACE_" + status))
        if current is not None:
            step(current, "SUPERSEDED", stamp, rid)
        currents[mid] = (rid, step(rid, "ACTIVATED", stamp), "ACTIVE")
    require(flow == db.execute("SELECT * FROM availability_events ORDER BY event_sequence").fetchall())
    for mid, owner, stamp, current in db.execute("SELECT * FROM memories"):
        check_id(mid)
        check_time(stamp)
        require(owner == wid and counts[mid] and current == currents.get(mid, (None,))[0])
        require(db.execute("SELECT created_at FROM memory_revisions WHERE memory_id=? "
                           "AND revision_number=1", (mid,)).fetchone() == (stamp,))


def validate(db: Connection) -> Initialization:
    if db.execute("PRAGMA application_id").fetchone() != (APPLICATION_ID,):
        raise CoreError(E.WORKSPACE_INVALID)
    if db.execute("PRAGMA user_version").fetchone() != (SCHEMA_VERSION,):
        raise CoreError(E.SCHEMA_UNSUPPORTED)
    actual = sorted(r[0] for r in db.execute("SELECT sql FROM sqlite_schema WHERE sql IS NOT NULL"))
    base = ddl("schema.sql")
    require(actual in (sorted(base), sorted(base + ddl("immutable.sql"))))
    require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)])
    require(db.execute("PRAGMA foreign_key_check").fetchone() is None)
    meta = db.execute("SELECT * FROM workspace_metadata").fetchall()
    require(len(meta) == 1 and meta[0][0] == 1)
    info = WorkspaceInfo(*meta[0][1:])
    events = db.execute("SELECT * FROM audit_events ORDER BY audit_sequence").fetchall()
    require(events)
    initial = Initialization(info, events[0][1])
    require(events[0] == initial.audit_row())
    expected = Counter(expected_events(db, info.workspace_id))
    for seq, row in enumerate(events[1:], 2):
        n, operation, action, owner, outcome, details, stamp = row
        check_id(operation)
        require(n == seq and owner == info.workspace_id and outcome == "SUCCESS")
        if action == "CONTEXT_PREPARED":
            check_time(stamp)
            continue
        signature = (action, details, stamp)
        require(expected[signature] == 1)
        del expected[signature]
    require(not expected)
    replay(db, info.workspace_id, events[1:])
    return initial
