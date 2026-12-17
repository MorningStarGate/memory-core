"""La decisión, la vigencia y la utilización son dimensiones independientes."""
from dataclasses import dataclass

from .errors import CoreError, ErrorCode as E
from .records import SourceRef


@dataclass(frozen=True, slots=True)
class Memory:
    memory_id: str
    current_revision_id: str | None
    generation: int | None
    availability: str | None


@dataclass(frozen=True, slots=True)
class Revision:
    memory_id: str
    revision_id: str
    revision_number: int
    base_revision_id: str | None
    text: str
    sources: tuple[SourceRef, ...]
    state: str
    availability: str | None
    generation: int | None
    is_current: bool
    stale: bool
    eligible: bool
    selected: bool = False


@dataclass(frozen=True, slots=True)
class Presentation:
    presentation_id: str
    revision_id: str
    operator_ref: str
    decision: str
    document: bytes
    sha256: str


def effect(revision: Revision, memory: Memory, decision: str) -> str:
    if revision.state != "DRAFT":
        raise CoreError(E.DECISION_CONFLICT)
    if decision == "REJECT":
        return "REJECT_DRAFT"
    if decision != "CONFIRM":
        raise CoreError(E.DECISION_CONFLICT)
    if revision.base_revision_id != memory.current_revision_id:
        raise CoreError(E.REVISION_CONFLICT)
    if memory.current_revision_id is None:
        return "ACTIVATE_INITIAL"
    return "REPLACE_ARCHIVED" if memory.availability == "ARCHIVED" else "REPLACE_ACTIVE"


def transition(revision: Revision, event: str):
    if revision.availability == "SUPERSEDED":
        raise CoreError(E.MEMORY_SUPERSEDED)
    if not revision.is_current or revision.state != "CONFIRMED":
        raise CoreError(E.REVIEW_REQUIRED)
    if (revision.availability, event) not in (("ACTIVE", "ARCHIVED"), ("ARCHIVED", "RESTORED")):
        raise CoreError(E.DECISION_CONFLICT)
