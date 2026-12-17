from ..domain.audit import AuditEvent
from ..services.workspace import Workspace


def list_audit_events(handle: Workspace, *, after_sequence=0, limit=100,
                      operation_type=None) -> tuple[AuditEvent, ...]:
    """Página en orden ascendente. El cursor es exclusivo."""
    if (type(after_sequence) is not int or not 0 <= after_sequence < 2**63
            or type(limit) is not int or not 1 <= limit <= 1000
            or (operation_type is not None and not isinstance(operation_type, str))):
        raise ValueError("Invalid audit filter")
    with handle._transaction() as records:
        return records.audit_page(after_sequence, limit, operation_type)
