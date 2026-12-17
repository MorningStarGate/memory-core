from contextlib import ExitStack
from datetime import UTC, datetime

from ..domain.audit import DeliveryReceipt
from ..domain.context import Selection, Selected, Cancellation, require_eligible, valid_limits
from ..domain.entities import utc_text
from ..domain.errors import CoreError, ErrorCode as E
from ..formats import context
from .workspace import Workspace


def create_selection(handle: Workspace, revision_ids) -> Selection:
    if not isinstance(revision_ids, (list, tuple)):
        raise CoreError(E.SELECTION_INVALID)
    keys = tuple(revision_ids)
    if not all(type(key) is str for key in keys) or len(keys) != len(set(keys)):
        raise CoreError(E.SELECTION_INVALID)
    entries = []
    wid = handle.info().workspace_id
    with handle._transaction() as repo:
        for n, rid in enumerate(keys, 1):
            revision = repo.revision(rid)
            require_eligible(revision)
            entries.append(Selected(wid, revision.memory_id, rid, revision.generation, n))
    return handle._selections.issue(entries)


def cancel_selection(handle: Workspace, selection: Selection) -> Cancellation:
    return handle._selections.cancel(selection)


def _resolve(repo, entries, wid):
    valid = []
    for n, entry in enumerate(entries, 1):
        if entry.workspace_id != wid or entry.position != n:
            raise CoreError(E.SELECTION_INVALID)
        revision = repo.revision(entry.revision_id)
        if (entry.memory_id != revision.memory_id or entry.generation != revision.generation
                or not revision.is_current or not revision.eligible):
            raise CoreError(E.SELECTION_INVALIDATED)
        require_eligible(revision)
        valid.append(revision)
    return valid


def _preliminary(handle, selection):
    # Solo referencias. Al salir ya no hay una lectura o reserva de SQLite en curso.
    with handle._transaction() as repo:
        entries = handle._selections.recognize(selection)
        rows = _resolve(repo, entries, handle.info().workspace_id)
        observed = tuple((r.memory_id, r.revision_id, r.generation) for r in rows)
    return observed


def _commit_context(handle, selection, max_memories, max_bytes):
    registry = handle._selections
    registry.recognize(selection)
    valid_limits(max_memories, max_bytes)
    observation = _preliminary(handle, selection)
    # La transacción empieza antes de la sección final. Sale antes de liberar su bloqueo.
    with ExitStack() as final:
        with handle._transaction(write=True) as repo:
            entries = registry.recognize(selection)
            revisions = _resolve(repo, entries, handle.info().workspace_id)
            if observation != tuple((r.memory_id, r.revision_id, r.generation) for r in revisions):
                raise CoreError(E.PREPARATION_CONFLICT)
            if len(revisions) > max_memories:
                raise CoreError(E.CAPACITY_EXCEEDED)
            raw = context.serialize(revisions)
            if len(raw) > max_bytes:
                raise CoreError(E.CAPACITY_EXCEEDED)
            final.enter_context(registry.final(selection))
            operation_id = repo.log_preparation(revisions, max_memories, max_bytes,
                                                 len(raw), utc_text(datetime.now(UTC)))
    return operation_id, raw


def prepare_context(handle: Workspace, selection: Selection, max_memories=None, max_bytes=None) -> bytes:
    return _commit_context(handle, selection, max_memories, max_bytes)[1]


def deliver_context(handle: Workspace, selection: Selection, consumer, *,
                    max_memories, max_bytes) -> DeliveryReceipt:
    """Un traspaso explícito local. Solo True acredita acuse del consumidor."""
    if not callable(consumer):
        raise TypeError("Consumer must be callable")
    operation_id, raw = _commit_context(handle, selection, max_memories, max_bytes)
    try:
        acknowledged = consumer(raw) is True
    except Exception:
        # La operación ya fue confirmada. No repetir ni suponer recepción.
        acknowledged = False
    return DeliveryReceipt(operation_id, True, "ACKNOWLEDGED" if acknowledged else "UNKNOWN")
