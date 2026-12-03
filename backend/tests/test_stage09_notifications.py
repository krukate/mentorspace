from datetime import timedelta

import pytest
from django.db import transaction
from django.utils import timezone

from apps.communications.models import Notification
from apps.communications.services import notify_mentoring_event
from apps.mentoring.models import MentoringEvent, MentoringPair
from tests.test_stage05_mentoring import domain, post
from tests.test_stage071_assignments import assign, scenario

NOTICES = "/api/v1/notifications/"
PAIRS = "/api/v1/mentoring/pairs/"


def test_message_notices_are_private_and_read_is_idempotent(client, scenario):
    client.force_login(scenario["mentor"])
    pair_url = f"{PAIRS}{scenario['pair'].pk}/"
    assert post(client, pair_url + "messages/", {"text": "Закрытый текст"}).status_code == 201
    assert client.get(NOTICES + "unread/").json() == {"count": 0}

    client.force_login(scenario["pupil"])
    assert client.get(NOTICES).json()["count"] == 0
    chats = client.get("/api/v1/chats/").json()
    assert chats[0]["unread"] == 1
    message_id = client.get(pair_url + "messages/").json()["results"][0]["id"]
    client.force_login(scenario["hr"])
    assert client.get("/api/v1/chats/").json() == []
    assert post(client, pair_url + "messages/read/", {"ids": [message_id]}).status_code == 404
    client.force_login(scenario["pupil"])
    assert post(client, pair_url + "messages/read/", {"ids": [message_id]}).json() == {"updated": 1}
    assert post(client, pair_url + "messages/read/", {"ids": [message_id]}).json() == {"updated": 0}
    assert client.get("/api/v1/chats/").json()[0]["unread"] == 0


def test_survey_notifications_and_rollback(client, scenario):
    client.force_login(scenario["hr"])
    with transaction.atomic():
        assert assign(client, scenario).status_code == 201
        transaction.set_rollback(True)
    assert Notification.objects.count() == 0
    created = assign(client, scenario)
    assert created.status_code == 201
    assert assign(client, scenario).status_code == 400
    cancel = f"/api/v1/surveys/assignments/{created.json()['id']}/cancel/"
    assert post(client, cancel).status_code == 200
    assert post(client, cancel).status_code == 400
    assert set(Notification.objects.values_list("recipient_id", "kind")) == {
        (scenario["e"].pk, "survey_assigned"), (scenario["e"].pk, "survey_cancelled"),
    }
    client.force_login(scenario["pupil"])
    assert post(client, NOTICES + "read-all/").json() == {"updated": 2}
    assert post(client, NOTICES + "read-all/").json() == {"updated": 0}


def test_pair_task_and_session_transitions_notify_expected_participants(client, domain):
    client.force_login(domain["hr"])
    created = post(client, PAIRS + "assign/", {
        "program_id": domain["prog"].pk, "mentor_id": domain["m"].pk, "mentee_id": domain["t"].pk,
    })
    assert created.status_code == 201, created.content
    pair = MentoringPair.objects.get(pk=created.json()["id"])
    event = MentoringEvent.objects.get(pair=pair, event_type="pair_assigned")
    notify_mentoring_event(event, pair)
    assert Notification.objects.filter(kind="pair_assigned").count() == 2

    client.force_login(domain["mentor"])
    start = timezone.now() + timedelta(days=2)
    created = post(client, f"{PAIRS}{pair.pk}/sessions/", {"planned_at": start.isoformat(), "topic": "Встреча"})
    assert created.status_code == 201, created.content
    session = f"/api/v1/mentoring/sessions/{created.json()['id']}/"
    for _ in range(2):
        assert client.patch(session, {"planned_at": (start + timedelta(days=1)).isoformat()}, content_type="application/json").status_code == 200
    assert post(client, session + "cancel/").status_code == 200

    created = post(client, f"{PAIRS}{pair.pk}/tasks/", {"title": "Задание", "description": "Описание"})
    assert created.status_code == 201, created.content
    task = f"/api/v1/mentoring/tasks/{created.json()['id']}/"
    deadline = {"due_at": start.isoformat()}
    for _ in range(2):
        change = client.patch(task + "deadline/", deadline, content_type="application/json")
        assert change.status_code == 200, change.content
    assert Notification.objects.filter(kind="task_due_changed").count() == 1

    client.force_login(domain["mentee"])
    assert client.patch(task + "deadline/", {"due_at": None}, content_type="application/json").status_code == 403
    submission = post(client, task + "submit/", {"result_text": "Результат"})
    assert submission.status_code == 201

    client.force_login(domain["mentor"])
    assert post(client, f"/api/v1/mentoring/submissions/{submission.json()['id']}/review/", {"accepted": True}).status_code == 201
    client.force_login(domain["hr"])
    assert post(client, f"{PAIRS}{pair.pk}/complete/", {"reason": "Завершено"}).status_code == 200
    assert set(Notification.objects.filter(recipient=domain["m"]).values_list("kind", flat=True)) == {
        "pair_assigned", "task_submitted", "pair_completed",
    }
    assert set(Notification.objects.filter(recipient=domain["t"]).values_list("kind", flat=True)) == {
        "pair_assigned", "task_assigned", "task_due_changed", "task_reviewed", "pair_completed",
        "session_scheduled", "session_rescheduled", "session_cancel",
    }
    assert Notification.objects.count() == 11
