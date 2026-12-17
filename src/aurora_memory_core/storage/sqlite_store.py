"""Adaptador local limitado al árbol de esta construcción experimental."""
import os
import re
import sqlite3
import stat
from contextlib import closing, contextmanager
from pathlib import Path

from ..domain.entities import Initialization, WorkspaceInfo
from ..domain.errors import CoreError, ErrorCode
from . import schema
from .records import Repository

TIMEOUT_SECONDS = 8.0


def _ordinary(path: Path, directory: bool) -> None:
    item = path.lstat()
    redirected = getattr(item, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    valid = stat.S_ISDIR(item.st_mode) if directory else (
        stat.S_ISREG(item.st_mode) and item.st_nlink == 1
    )
    if redirected or not valid:
        raise CoreError(ErrorCode.WORKSPACE_INVALID)


def _authorize(path: Path) -> None:
    root = Path(__file__).absolute().parents[3]
    if not path.is_absolute() or not path.is_relative_to(root) or path == root:
        raise CoreError(ErrorCode.WORKSPACE_INVALID)
    for piece in path.relative_to(root).parts:
        if (not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", piece)
                or piece.endswith(".") or Path(piece).is_reserved()):
            raise CoreError(ErrorCode.WORKSPACE_INVALID)
    if path.suffix != ".sqlite":
        raise CoreError(ErrorCode.WORKSPACE_INVALID)
    for parent in reversed(path.parents):
        _ordinary(parent, directory=True)
    for suffix in ("-wal", "-shm", "-journal"):
        if os.path.lexists(str(path) + suffix):
            raise CoreError(ErrorCode.WORKSPACE_INVALID)


@contextmanager
def _session(path: Path, *, create: bool, write: bool = False):
    try:
        _authorize(path)
        if create:
            # La reserva exclusiva precede incluso a la apertura del motor.
            with path.open("xb"):
                pass
        _ordinary(path, directory=False)
        if not create:
            with path.open("rb") as stream:
                header = stream.read(100)
            if (len(header) != 100 or header[:16] != b"SQLite format 3\x00"
                    or header[18:20] != b"\x01\x01"):
                raise CoreError(ErrorCode.WORKSPACE_INVALID)
        mode = "mode=rw" if create or write else "mode=ro"
        uri = path.as_uri() + "?" + mode
        with closing(sqlite3.connect(uri, uri=True, timeout=TIMEOUT_SECONDS,
                                     isolation_level=None)) as db:
            db.execute("PRAGMA temp_store = MEMORY")
            db.execute("PRAGMA trusted_schema = OFF")
            db.execute("PRAGMA foreign_keys = ON")
            if db.execute("PRAGMA foreign_keys").fetchone() != (1,):
                raise CoreError(ErrorCode.PERSISTENCE_FAILURE)
            db.execute("PRAGMA recursive_triggers = ON")
            if create or write:
                if db.execute("PRAGMA journal_mode").fetchone() != ("delete",):
                    raise CoreError(ErrorCode.PERSISTENCE_FAILURE)
                db.execute("PRAGMA synchronous = FULL")
            else:
                db.execute("PRAGMA query_only = ON")
            yield db
    except (FileExistsError, FileNotFoundError, NotADirectoryError, IsADirectoryError):
        raise CoreError(ErrorCode.WORKSPACE_INVALID) from None
    except sqlite3.Error as error:
        code = getattr(error, "sqlite_errorcode", 0) & 255
        if code in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
            raise CoreError(ErrorCode.PREPARATION_CONFLICT if write else ErrorCode.PERSISTENCE_FAILURE) from None
        if code in (sqlite3.SQLITE_CORRUPT, sqlite3.SQLITE_NOTADB, sqlite3.SQLITE_CONSTRAINT):
            raise CoreError(ErrorCode.INTEGRITY_FAILURE) from None
        raise CoreError(ErrorCode.PERSISTENCE_FAILURE) from None
    except OSError:
        raise CoreError(ErrorCode.PERSISTENCE_FAILURE) from None


class SQLiteStore:
    def initialize(self, location: Path, event: Initialization) -> WorkspaceInfo:
        with _session(location, create=True) as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                schema.initialize(db, event)
                if schema.validate(db) != event:
                    raise CoreError(ErrorCode.INTEGRITY_FAILURE)
                db.execute("COMMIT")
            except BaseException:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise
            if schema.validate(db) != event:
                raise CoreError(ErrorCode.INTEGRITY_FAILURE)
            return event.info

    def recognize(self, location: Path) -> WorkspaceInfo:
        with _session(location, create=False) as db:
            db.execute("BEGIN")
            event = schema.validate(db)
            db.execute("COMMIT")
            return event.info

    @contextmanager
    def transaction(self, location: Path, info: WorkspaceInfo, *, write: bool):
        with _session(location, create=False, write=write) as db:
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            try:
                if schema.validate(db).info != info:
                    raise CoreError(ErrorCode.WORKSPACE_MISMATCH)
                if write:
                    schema.guard_legacy_write(db)
                yield Repository(db, info.workspace_id)
                if write and schema.validate(db).info != info:
                    raise CoreError(ErrorCode.INTEGRITY_FAILURE)
                db.execute("COMMIT")
            except BaseException:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise
