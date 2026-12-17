"""MC-REVIEW-1. El orden se fija aquí, no depende de las consultas SQL."""
import hashlib

from .canonical import canonical
from ..domain.review import Presentation

FORMAT = "MC-REVIEW-1"


def render(pid, wid, memory_id, rid, number, base, observed, generation, operator,
           decision, effect, body, sources):
    data = dict(version=1, presentation_id=pid, workspace_id=wid, memory_id=memory_id,
                revision_id=rid, revision_number=number, base_revision_id=base,
                observed_current_revision_id=observed, observed_generation=generation,
                operator_ref=operator, decision=decision, effect=effect, text=body,
                sources=[dict(message_id=mid, content=content) for mid, content in sources])
    raw = canonical(data)
    return Presentation(pid, rid, operator, decision, raw, hashlib.sha256(raw).hexdigest())
