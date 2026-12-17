from threading import RLock
from pathlib import Path

from ..domain.entities import Initialization, WorkspaceInfo
from ..domain.errors import CoreError, ErrorCode
from ..runtime.selections import Registry
from ..storage.contracts import WorkspaceStore


class Workspace:
    """Sesión sin conexión pública. La identidad se contrasta en cada transacción."""
    __slots__ = ("_store", "_location", "_info", "_pending", "_lock", "_selections")

    def __init__(self, store: WorkspaceStore, location: Path, info: WorkspaceInfo):
        self._lock = RLock()
        self._selections = Registry()
        self._pending = {}
        self._store = store
        self._location = location
        self._info: WorkspaceInfo | None = info

    def info(self) -> WorkspaceInfo:
        if self._info is None:
            raise CoreError(ErrorCode.WORKSPACE_INVALID)
        return self._info

    def _transaction(self, *, write=False):
        return self._store.transaction(self._location, self.info(), write=write)

    def close(self) -> None:
        self._selections.close()
        with self._lock:
            self._pending.clear()
            self._info = None


def create(store: WorkspaceStore, location: Path) -> Workspace:
    return Workspace(store, location, store.initialize(location, Initialization.new()))


def reopen(store: WorkspaceStore, location: Path) -> Workspace:
    return Workspace(store, location, store.recognize(location))
