from ..domain.errors import CoreError, ErrorCode as E
from ..domain.records import Message, SourceRef, references
from ..storage.contracts import Records
from .workspace import Workspace


def checked(records: Records, wid: str, sources) -> tuple[SourceRef, ...]:
    refs = references(wid, sources)
    if any(records.message(ref.message_id) is None for ref in refs):
        raise CoreError(E.SOURCE_INVALID)
    return refs


def validate_sources(handle: Workspace, sources) -> tuple[SourceRef, ...]:
    with handle._transaction() as records:
        return checked(records, handle.info().workspace_id, sources)


def get_sources(handle: Workspace, revision_id: str) -> tuple[Message, ...]:
    with handle._transaction() as records:
        result = records.sources(revision_id)
        if not result:
            raise CoreError(E.SOURCE_INVALID)
        return result
