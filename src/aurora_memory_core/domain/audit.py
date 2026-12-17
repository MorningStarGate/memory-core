from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AuditEvent:
    audit_sequence: int
    operation_id: str
    operation_type: str
    entity_ref: str
    outcome: str
    metadata: str
    occurred_at: str


@dataclass(frozen=True, slots=True)
class DeliveryReceipt:
    operation_id: str
    committed: bool
    reception: str
