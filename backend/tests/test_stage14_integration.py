from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from django.db import connections
from django.test import Client

from apps.audit.models import AuditEvent
from apps.communications.models import Notification
from apps.mentoring.models import MentorProfile, MentoringPair, ProgramParticipant
from tests.test_stage05_mentoring import domain, person, post


@pytest.mark.django_db(transaction=True)
def test_concurrent_assignments_produce_one_pair_and_one_event(domain):
    ready = Barrier(2, timeout=10)
    url = "/api/v1/mentoring/pairs/assign/"
    payload = {"program_id": domain["prog"].pk, "mentor_id": domain["m"].pk, "mentee_id": domain["t"].pk}

    def assign():
        try:
            client = Client()
            client.force_login(domain["hr"])
            ready.wait()
            return post(client, url, payload).status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as executor:
        requests = [executor.submit(assign) for _ in range(2)]
        assert sorted(request.result(timeout=15) for request in requests) == [201, 409]

    pair = MentoringPair.objects.get(program=domain["prog"])
    assert AuditEvent.objects.filter(action="pair_assigned", entity_id=pair.pk).count() == 1
    assert Notification.objects.filter(kind="pair_assigned").count() == 2


def test_private_writes_require_csrf_and_validate_json(domain):
    pair = MentoringPair.objects.create(
        program=domain["prog"], mentor=domain["m"], mentee=domain["t"], assigned_by=domain["h"],
    )
    url = f"/api/v1/mentoring/pairs/{pair.pk}/messages/"
    client = Client(enforce_csrf_checks=True)
    assert client.get(url).status_code == 403
    client.force_login(domain["mentor"])
    assert post(client, url, {"text": "Сообщение"}).status_code == 403
    client.get("/api/v1/auth/csrf/")
    csrf = client.cookies["csrftoken"].value
    invalid = client.post(url, "{", content_type="application/json", HTTP_X_CSRFTOKEN=csrf)
    assert invalid.status_code == 400
    valid = client.post(url, {"text": "<b>Текст</b>"}, content_type="application/json", HTTP_X_CSRFTOKEN=csrf)
    assert valid.status_code == 201
    response = client.get(url)
    assert response.json()["results"][0]["text"] == "<b>Текст</b>"
    assert set(str(response["Cache-Control"]).split(", ")) >= {"private", "no-store"}


def test_replacement_preserves_old_history_and_separates_new_conversation(client, domain):
    program = domain["prog"]
    replacement, employee = person("replacement@example.test", "mentor")
    MentorProfile.objects.create(employee=employee, capacity=1, is_available=True)
    ProgramParticipant.objects.create(program=program, employee=employee, role="mentor")
    assign_url = "/api/v1/mentoring/pairs/assign/"
    client.force_login(domain["hr"])
    payload = {"program_id": program.pk, "mentor_id": domain["m"].pk, "mentee_id": domain["t"].pk}
    assert post(client, assign_url, {**payload, "mentor_id": "invalid"}).status_code == 400
    created = post(client, assign_url, payload)
    old_pair = created.json()["id"]
    previous_chat = f"/api/v1/mentoring/pairs/{old_pair}/messages/"
    client.force_login(domain["mentor"])
    assert post(client, previous_chat, {"text": "Прежний диалог"}).status_code == 201

    client.force_login(domain["hr"])
    replace_url = f"/api/v1/mentoring/pairs/{old_pair}/replace-mentor/"
    assert post(client, replace_url, {"mentor_id": {}, "reason": "Смена"}).status_code == 400
    result = post(client, replace_url, {"mentor_id": employee.pk, "reason": "Смена"})
    assert result.status_code == 200, result.content
    new_pair = result.json()["id"]
    current_chat = f"/api/v1/mentoring/pairs/{new_pair}/messages/"

    client.force_login(replacement)
    assert client.get(previous_chat).status_code == 404
    assert client.get(current_chat).json()["results"] == []
    client.force_login(domain["mentor"])
    assert client.get(previous_chat).json()["results"][0]["text"] == "Прежний диалог"
    assert post(client, previous_chat, {"text": "Позднее сообщение"}).status_code == 403
    assert client.get(current_chat).status_code == 404
    assert AuditEvent.objects.filter(action="pair_mentor_replaced", entity_id=old_pair).count() == 1
