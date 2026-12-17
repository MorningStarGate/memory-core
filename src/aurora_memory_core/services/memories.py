from datetime import UTC, datetime
from uuid import uuid4

from ..domain.entities import utc_text
from ..domain.records import Draft, text as validate_text
from .provenance import checked
from .workspace import Workspace


def create_memory(handle: Workspace, text: str, sources) -> Draft:
    validate_text(text)
    with handle._transaction(write=True) as records:
        wid = handle.info().workspace_id
        refs = checked(records, wid, sources)
        item = Draft(wid, str(uuid4()), str(uuid4()), text, refs, utc_text(datetime.now(UTC)))
        records.add_draft(item)
        return item
