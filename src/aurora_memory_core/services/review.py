from dataclasses import replace
from datetime import UTC, datetime
from uuid import uuid4

from ..domain.entities import utc_text
from ..domain.errors import CoreError, ErrorCode as E
from ..domain.records import text as validate_text
from ..domain.review import Presentation, effect, transition
from ..formats.review import render
from .provenance import checked


def get_memory(handle, memory_id):
    with handle._transaction() as repo:
        return repo.memory(memory_id)


def get_revision(handle, revision_id):
    with handle._transaction() as repo:
        return repo.revision(revision_id)


def list_revisions(handle, memory_id):
    with handle._transaction() as repo:
        return repo.revisions(memory_id)


def propose_revision(handle, memory_id, text, sources, expected_current_revision_id):
    validate_text(text)
    with handle._transaction(write=True) as repo:
        current = repo.memory(memory_id)
        if current.current_revision_id != expected_current_revision_id:
            raise CoreError(E.REVISION_CONFLICT)
        refs = checked(repo, handle.info().workspace_id, sources)
        return repo.propose(current, str(uuid4()), text, refs, utc_text(datetime.now(UTC)))


def _issue(repo, wid, rid, operator, decision, pid):
    rev = repo.revision(rid)
    memory = repo.memory(rev.memory_id)
    intent = effect(rev, memory, decision)
    doc = render(pid, wid, rev.memory_id, rid, rev.revision_number, rev.base_revision_id,
                 memory.current_revision_id, memory.generation, operator, decision, intent,
                 rev.text, [(m.message_id, m.content) for m in repo.sources(rid)])
    return doc, memory, intent


def present_review(handle, revision_id, operator_ref, decision):
    validate_text(operator_ref)
    with handle._lock:
        pid = str(uuid4())
        with handle._transaction() as repo:
            doc, _, _ = _issue(repo, handle.info().workspace_id, revision_id, operator_ref, decision, pid)
        handle._pending[pid] = doc
        return replace(doc)


def submit_review(handle, revision_id, presentation, operator_ref, decision):
    with handle._lock:
        wid = handle.info().workspace_id
        if not isinstance(presentation, Presentation):
            raise CoreError(E.PRESENTATION_REQUIRED)
        pid = presentation.presentation_id
        original = handle._pending.get(pid)
        if original is None:
            raise CoreError(E.PRESENTATION_INVALIDATED)
        if (original != presentation or original.revision_id != revision_id
                or original.operator_ref != operator_ref or original.decision != decision):
            raise CoreError(E.PRESENTATION_MISMATCH)
        with handle._transaction(write=True) as repo:
            refreshed, current, intent = _issue(repo, wid, revision_id, operator_ref, decision, pid)
            if refreshed != original:
                raise CoreError(E.PRESENTATION_MISMATCH)
            repo.decide(refreshed, current, intent, utc_text(datetime.now(UTC)))
            result = repo.revision(revision_id)
        del handle._pending[pid]
        return result


def reconstruct_review(handle, revision_id):
    with handle._transaction() as repo:
        return repo.history(revision_id)


def _change(handle, rid, action):
    with handle._transaction(write=True) as repo:
        transition(repo.revision(rid), action)
        repo.change(rid, action, utc_text(datetime.now(UTC)))
        return repo.revision(rid)


def archive_revision(handle, revision_id):
    return _change(handle, revision_id, "ARCHIVED")


def restore_revision(handle, revision_id):
    return _change(handle, revision_id, "RESTORED")
