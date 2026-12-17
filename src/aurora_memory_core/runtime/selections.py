"""La exclusión final abarca la auditoría y la confirmación de SQLite."""
from contextlib import contextmanager
from secrets import token_hex
from threading import Lock

from ..domain.context import Selection, Cancellation
from ..domain.errors import CoreError, ErrorCode as E


class Registry:
    def __init__(self):
        self._lock = Lock()
        self._live = {}
        self._closed = False

    def issue(self, entries):
        with self._lock:
            if self._closed:
                raise CoreError(E.SELECTION_INVALIDATED)
            selection = Selection(token_hex(32), tuple(entries))
            self._live[selection.token] = (selection, 0)
            return selection

    def _lookup(self, selection):
        if type(selection) is not Selection or type(selection.token) is not str:
            raise CoreError(E.SELECTION_INVALID)
        record = self._live.get(selection.token)
        if self._closed or record is None:
            raise CoreError(E.SELECTION_INVALIDATED)
        if record[0] is not selection:
            raise CoreError(E.SELECTION_INVALID)
        return record

    def recognize(self, selection):
        with self._lock:
            return self._lookup(selection)[0].entries

    def _revoke(self, selection):
        original, count = self._lookup(selection)
        del self._live[original.token]
        return Cancellation(original.token, count)

    def cancel(self, selection):
        with self._lock:
            return self._revoke(selection)

    @contextmanager
    def final(self, selection):
        with self._lock:
            original, count = self._lookup(selection)
            yield
            # El gestor exterior solo avanza aquí después del COMMIT efectivo.
            self._live[original.token] = (original, count + 1)

    def close(self):
        with self._lock:
            self._closed = True
            self._live.clear()
