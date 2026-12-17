"""Catálogo documental. 002.5 emite únicamente los errores aplicables."""
from enum import StrEnum, auto


class ErrorCode(StrEnum):
    def _generate_next_value_(name, start, count, last_values):
        return name

    WORKSPACE_INVALID = auto()
    SCHEMA_UNSUPPORTED = auto()
    CONVERSATION_NOT_FOUND = auto()
    MESSAGE_NOT_FOUND = auto()
    SOURCE_REQUIRED = auto()
    SOURCE_INVALID = auto()
    SOURCE_DUPLICATE = auto()
    WORKSPACE_MISMATCH = auto()
    REVISION_CONFLICT = auto()
    REVIEW_REQUIRED = auto()
    DECISION_CONFLICT = auto()
    MEMORY_ARCHIVED = auto()
    MEMORY_SUPERSEDED = auto()
    SELECTION_INVALID = auto()
    CAPACITY_EXCEEDED = auto()
    INTEGRITY_FAILURE = auto()
    PERSISTENCE_FAILURE = auto()
    PRESENTATION_REQUIRED = auto()
    PRESENTATION_MISMATCH = auto()
    PRESENTATION_INVALIDATED = auto()
    SELECTION_INVALIDATED = auto()
    SERIALIZATION_INVALID = auto()
    PREPARATION_CONFLICT = auto()


class CoreError(Exception):
    def __init__(self, code: ErrorCode):
        self.code = code
        super().__init__(code.value)
