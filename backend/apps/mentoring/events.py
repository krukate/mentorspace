from apps.audit.services import record_event
from apps.communications.services import MENTORING_NOTICES, notify_mentoring_event

from .models import MentoringEvent


def record_mentoring_event(*, actor, program, event_type, pair=None, details=None):
    event = MentoringEvent.objects.create(
        actor=actor, program=program, pair=pair, event_type=event_type, details=details or {},
    )
    entity_type, entity_id = "program", event.program_id
    for key in ("session", "task", "stage"):
        if value := event.details.get(f"{key}_id"):
            entity_type, entity_id = key, value
            break
    else:
        if event.pair_id:
            entity_type, entity_id = "pair", event.pair_id

    record_event(
        actor.user, event.event_type, entity_type, entity_id, source_id=event.pk,
        before=event.details.get("from"), after=event.details.get("to"),
    )
    if event_type in MENTORING_NOTICES:
        notify_mentoring_event(event, pair)
    return event
