from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

from .errors import CoreError, ErrorCode

SCHEMA_VERSION = 1


@dataclass(frozen=True, slots=True)
class WorkspaceInfo:
    workspace_id: str
    schema_version: int
    created_at: str

    def __post_init__(self):
        if self.schema_version != SCHEMA_VERSION:
            raise CoreError(ErrorCode.SCHEMA_UNSUPPORTED)
        check_id(self.workspace_id)
        try:
            valid = utc_text(datetime.fromisoformat(self.created_at)) == self.created_at
        except (ValueError, TypeError, OverflowError):
            valid = False
        if not valid:
            raise CoreError(ErrorCode.INTEGRITY_FAILURE)


def check_id(value: str) -> None:
    try:
        parsed = UUID(value)
        if parsed.version == 4 and str(parsed) == value:
            return
    except (ValueError, AttributeError, TypeError):
        pass
    raise CoreError(ErrorCode.INTEGRITY_FAILURE)


def utc_text(value: datetime) -> str:
    if value.tzinfo is None:
        raise ValueError("UTC required")
    return value.astimezone(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")


@dataclass(frozen=True, slots=True)
class Initialization:
    info: WorkspaceInfo
    operation_id: str

    def __post_init__(self):
        check_id(self.operation_id)
        if self.operation_id == self.info.workspace_id:
            raise CoreError(ErrorCode.INTEGRITY_FAILURE)

    @classmethod
    def new(cls):
        info = WorkspaceInfo(str(uuid4()), SCHEMA_VERSION, utc_text(datetime.now(UTC)))
        return cls(info, str(uuid4()))

    def audit_row(self) -> tuple:
        return (1, self.operation_id, "WORKSPACE_INITIALIZED", self.info.workspace_id,
                "SUCCESS", "{}", self.info.created_at)
