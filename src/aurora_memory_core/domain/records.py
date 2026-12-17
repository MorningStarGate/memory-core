"""Datos originales y primera revisión."""
from dataclasses import dataclass, field

from .entities import check_id
from .errors import CoreError, ErrorCode as E

ROLES = ("user", "assistant", "system")


def text(value: str, *, optional=False) -> None:
    if value is None and optional:
        return
    if not isinstance(value, str) or not value.strip():
        raise CoreError(E.INTEGRITY_FAILURE)
    try:
        value.encode("utf-8")
    except UnicodeError:
        raise CoreError(E.SERIALIZATION_INVALID) from None


@dataclass(frozen=True, slots=True)
class Conversation:
    conversation_id: str
    workspace_id: str
    title: str | None
    created_at: str


@dataclass(frozen=True, slots=True)
class SourceRef:
    workspace_id: str
    message_id: str


@dataclass(frozen=True, slots=True)
class Message:
    workspace_id: str
    message_id: str
    conversation_id: str
    position: int
    role: str
    content: str
    created_at: str

    @property
    def ref(self) -> SourceRef:
        return SourceRef(self.workspace_id, self.message_id)


@dataclass(frozen=True, slots=True)
class Draft:
    workspace_id: str
    memory_id: str
    revision_id: str
    text: str
    sources: tuple[SourceRef, ...]
    created_at: str
    revision_number: int = field(default=1, init=False)
    state: str = field(default="DRAFT", init=False)


def references(workspace_id: str, sources) -> tuple[SourceRef, ...]:
    if sources is None:
        raise CoreError(E.SOURCE_REQUIRED)
    if not isinstance(sources, (tuple, list)):
        raise CoreError(E.SOURCE_INVALID)
    refs = tuple(sources)
    if not refs:
        raise CoreError(E.SOURCE_REQUIRED)
    for ref in refs:
        if not isinstance(ref, SourceRef):
            raise CoreError(E.SOURCE_INVALID)
        if ref.workspace_id != workspace_id:
            raise CoreError(E.WORKSPACE_MISMATCH)
    seen = set()
    for ref in refs:
        try:
            check_id(ref.message_id)
        except CoreError:
            raise CoreError(E.SOURCE_INVALID) from None
        if ref.message_id in seen:
            raise CoreError(E.SOURCE_DUPLICATE)
        seen.add(ref.message_id)
    return refs
