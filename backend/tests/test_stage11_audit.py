from django.db import transaction
from django.utils import timezone

from apps.audit.models import AuditEvent
from apps.mentoring.models import MentoringProgram
from tests.test_stage05_mentoring import domain, person, post
from tests.test_stage071_assignments import assign, scenario

AUDIT = "/api/v1/audit/events/"


def test_program_events_use_session_actor_and_rollback(client, domain):
    client.force_login(domain["hr"])
    url = "/api/v1/mentoring/programs/"
    payload = {"title": "DEMO", "program_type": "adaptation", "start_date": str(timezone.localdate())}
    with transaction.atomic():
        assert post(client, url, payload).status_code == 201
        assert AuditEvent.objects.count() == 1
        transaction.set_rollback(True)
    assert not MentoringProgram.objects.filter(title="DEMO").exists()
    assert AuditEvent.objects.count() == 0

    program = post(client, url, {**payload, "actor": domain["mentor"].pk}).json()
    assert post(client, f"{url}{program['id']}/start/").status_code == 200
    assert post(client, f"{url}{program['id']}/start/").status_code == 409
    result = client.get(AUDIT, {"entity_type": "program", "entity_id": program["id"], "action": "program_start", "start": str(timezone.localdate())})
    assert result.status_code == 200, result.content
    assert result.json()["count"] == 1
    event = result.json()["results"][0]
    assert event["actor"] == domain["hr"].pk
    assert event["metadata"]["from_status"] == "draft"
    assert event["metadata"]["to_status"] == "active"
    assert post(client, AUDIT, {"actor": domain["mentor"].pk}).status_code == 405


def test_audit_omits_private_content_and_cannot_be_read_by_participants(client, scenario):
    client.force_login(scenario["hr"])
    assignment = assign(client, scenario)
    assert assignment.status_code == 201
    client.force_login(scenario["mentor"])
    path = f"/api/v1/mentoring/pairs/{scenario['pair'].pk}/messages/"
    assert post(client, path, {"text": "Скрытое содержание сообщения"}).status_code == 201
    assert client.get(AUDIT).status_code == 403

    admin, _ = person("audit-admin@example.test", "admin")
    client.force_login(admin)
    grant = post(client, "/api/v1/surveys/access-grants/", {
        "grantee": scenario["m"].pk, "respondent": scenario["e"].pk,
        "program": scenario["program"].pk, "pair": scenario["pair"].pk, "can_view_answers": True,
    })
    assert grant.status_code == 201, grant.content
    revoke_url = f"/api/v1/surveys/access-grants/{grant.json()['id']}/revoke/"
    assert post(client, revoke_url).status_code == 200
    assert post(client, revoke_url).status_code == 200
    client.force_login(scenario["hr"])
    result = client.get(AUDIT).json()
    assert [event["action"] for event in result["results"]] == [
        "survey_access_revoked", "survey_access_granted", "survey_assigned",
    ]
    assert all(event["metadata"] == {} for event in result["results"])
