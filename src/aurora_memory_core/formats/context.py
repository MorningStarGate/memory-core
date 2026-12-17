"""MC-CONTEXT-1, sin campos variables ni contenido conversacional."""
from .canonical import canonical

FORMAT = "MC-CONTEXT-1"


def encode_item(revision):
    return canonical(dict(id=revision.memory_id, revision=revision.revision_number,
                          text=revision.text, sources=[ref.message_id for ref in revision.sources]))


def serialize(revisions) -> bytes:
    payload = bytearray(b'{"version":1,"memories":[')
    for position, revision in enumerate(revisions):
        if position:
            payload.extend(b",")
        payload.extend(encode_item(revision))
    payload.extend(b"]}")
    return bytes(payload)
