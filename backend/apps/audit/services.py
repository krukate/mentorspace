from django.db import connection

from .models import AuditEvent


def record_event(actor, action, entity_type, entity_id, *, source_id=None, before=None, after=None):
    """Record explicit business metadata inside the transaction that changes the object."""
    if not connection.in_atomic_block:
        raise RuntimeError("Audit events require a business transaction.")
    metadata = {
        key: value
        for key, value in (("source_id", source_id), ("from_status", before), ("to_status", after))
        if value is not None
    }
    return AuditEvent.objects.create(
        actor=actor, action=action, entity_type=entity_type, entity_id=entity_id, metadata=metadata,
    )
