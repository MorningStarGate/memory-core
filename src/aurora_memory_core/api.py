"""Composición de las sesiones de MC-01."""
from pathlib import Path

from .domain.entities import WorkspaceInfo
from .services import workspace
from .storage.sqlite_store import SQLiteStore


def create_workspace(location: str | Path) -> workspace.Workspace:
    return workspace.create(SQLiteStore(), Path(location))


def open_workspace(location: str | Path) -> workspace.Workspace:
    return workspace.reopen(SQLiteStore(), Path(location))


def get_workspace_info(handle: workspace.Workspace) -> WorkspaceInfo:
    return handle.info()


def close_workspace(handle: workspace.Workspace) -> None:
    handle.close()
