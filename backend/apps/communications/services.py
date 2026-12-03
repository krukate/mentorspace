from .models import Notification


MENTORING_NOTICES = {
    "pair_assigned": ("Назначена наставническая пара", ("mentor", "mentee")),
    "pair_completed": ("Наставническая пара завершена", ("mentor", "mentee")),
    "session_scheduled": ("Запланирована встреча", ("mentee",)),
    "session_rescheduled": ("Изменена встреча", ("mentee",)),
    "session_cancel": ("Встреча отменена", ("mentee",)),
    "task_assigned": ("Назначено задание", ("mentee",)),
    "task_due_changed": ("Изменён срок задания", ("mentee",)),
    "task_submitted": ("Задание отправлено на проверку", ("mentor",)),
    "task_reviewed": ("Задание проверено", ("mentee",)),
}


def notify(recipient_id, kind, source_id, title, path):
    Notification.objects.get_or_create(
        recipient_id=recipient_id, kind=kind, source_id=source_id,
        defaults={"title": title, "path": path},
    )


def notify_mentoring_event(event, pair):
    title, participants = MENTORING_NOTICES[event.event_type]
    for participant in participants:
        recipient_id = getattr(pair, f"{participant}_id")
        if event.event_type == "pair_assigned" or recipient_id != event.actor_id:
            notify(recipient_id, event.event_type, event.pk, title, f"/mentoring/pairs/{pair.pk}")
