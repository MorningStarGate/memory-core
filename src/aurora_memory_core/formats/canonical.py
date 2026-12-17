"""Codificación interna común a los formatos 1 de revisión y contexto."""
from ..domain.errors import CoreError, ErrorCode as E


def _encode(value):
    if value is None:
        return "null"
    if type(value) is int:
        return str(value)
    if isinstance(value, str):
        parts = []
        for char in value:
            if ord(char) < 32:
                parts.append(f"\\u{ord(char):04x}")
            elif char in ('"', '\\'):
                parts.append('\\' + char)
            else:
                parts.append(char)
        return '"' + ''.join(parts) + '"'
    if isinstance(value, dict):
        return '{' + ','.join(_encode(k) + ':' + _encode(v) for k, v in value.items()) + '}'
    if isinstance(value, list):
        return '[' + ','.join(map(_encode, value)) + ']'
    raise CoreError(E.SERIALIZATION_INVALID)


def canonical(value) -> bytes:
    try:
        return _encode(value).encode("utf-8")
    except UnicodeError:
        raise CoreError(E.SERIALIZATION_INVALID) from None
