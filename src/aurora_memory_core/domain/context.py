"""Autorización contextual inmutable y límites explícitos."""
from typing import NamedTuple

from .errors import CoreError, ErrorCode as E


class Selected(NamedTuple):
    workspace_id: str
    memory_id: str
    revision_id: str
    generation: int
    position: int


class Selection(NamedTuple):
    token: str
    entries: tuple[Selected, ...]


class Cancellation(NamedTuple):
    token: str
    committed_preparations: int


def valid_limits(max_memories, max_bytes):
    if not all(type(n) is int and n >= 0 for n in (max_memories, max_bytes)):
        raise CoreError(E.SELECTION_INVALID)


def require_eligible(revision):
    if revision.state != "CONFIRMED":
        raise CoreError(E.REVIEW_REQUIRED)
    if revision.availability == "ARCHIVED":
        raise CoreError(E.MEMORY_ARCHIVED)
    if revision.availability == "SUPERSEDED":
        raise CoreError(E.MEMORY_SUPERSEDED)
    if not revision.is_current or not revision.eligible or not revision.sources:
        raise CoreError(E.SELECTION_INVALID)
