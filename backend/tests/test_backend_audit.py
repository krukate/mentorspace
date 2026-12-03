from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Event

import pytest
from django.core.management import call_command, CommandError
from django.db import connection, connections, transaction
from django.test import TransactionTestCase
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.accounts.models import LoginAttempt, User
from apps.audit.models import AuditEvent
from apps.communications.models import Notification
from apps.idp import services
from apps.idp.models import DevelopmentGoal, DevelopmentPlan
from apps.mentoring.models import ProgramParticipant
from tests.test_stage071_assignments import BASE, answer, assign, person, scenario


@pytest.mark.parametrize("actor,owner,status", [
    ("mentor","m",201), ("mentor","h",201), ("mentor","x",403),
    ("hr","x",201), ("admin","x",201),
])
def test_template_visibility(client, scenario, actor, owner, status):
    d = scenario
    user = person("admin@audit.test","admin")[0] if actor == "admin" else d[actor]
    client.force_login(user)
    template = d["template"]
    template.created_by = d[owner]
    template.save()
    if status == 403:
        assert template.pk not in [row["id"] for row in client.get(BASE+"templates/").json()["results"]]
        assert client.get(f"{BASE}templates/{template.pk}/").status_code == 404
    assert assign(client,d).status_code == status


def test_inactive_template(client, scenario):
    d = scenario
    client.force_login(d["hr"])
    assignment = assign(client,d).json()["id"]
    d["template"].is_active = False
    d["template"].save()
    assert assign(client,d,"followup").status_code == 400
    client.force_login(d["pupil"])
    assert answer(client,d,assignment).status_code == 400


@pytest.mark.parametrize("actor,status", [("mentor",200),("pupil",403),("stranger",404),("hr",200),("admin",200),("no_profile",403)])
def test_archive_pair(client, scenario, actor, status):
    d = scenario
    if actor in ("admin","no_profile"):
        user = User.objects.create_user(email="admin@audit.test")
        user.groups.add(d["hr"].groups.first())
        if actor == "admin":
            user = person("admin2@audit.test","admin")[0]
    else:
        user = d[actor]
    today = timezone.localdate()
    plan = DevelopmentPlan.objects.create(employee=d["e"],pair=d["pair"],period_start=today,period_end=today,status="completed")
    client.force_login(user)
    assert client.post(f"/api/v1/plans/{plan.pk}/archive/").status_code == status
    plan.refresh_from_db()
    assert bool(plan.archived_at) == (status == 200)


def test_notice_filters(client, scenario):
    client.force_login(scenario["hr"])
    url = "/api/v1/notifications/"
    for suffix in ("","?unread=true","?unread=false"):
        assert client.get(url+suffix).json()["count"] == 0
    ids = [Notification.objects.create(recipient=scenario["h"], source_id=i,kind="audit_test",read_at=date).pk
           for i,date in enumerate((None,timezone.now()),1)]
    for suffix,expected in [("",ids),("?unread=true",ids[:1]),("?unread=false",ids[1:])]:
        assert {row["id"] for row in client.get(url+suffix).json()["results"]} == set(expected)


def test_member_transition(client, scenario):
    d = scenario
    member = ProgramParticipant.objects.create(program=d["program"],employee=d["m"],role="mentor")
    url = f"/api/v1/mentoring/participants/{member.pk}/"
    client.force_login(d["hr"])
    def patch(status):
        return client.patch(url,{"status":status},content_type="application/json").status_code
    assert patch("completed") == 400
    d["pair"].status = "completed"
    d["pair"].save()
    assert patch("completed") == patch("completed") == 200
    assert patch("active") == 400
    assert AuditEvent.objects.filter(action="participant_status_changed",entity_id=member.pk,actor=d["hr"]).count() == 1


@pytest.mark.django_db
def test_login_cleanup():
    now = timezone.now()
    for key,age in [("expired",4),("recent",1),("active",0)]:
        LoginAttempt.objects.create(key=key,window_started=now-timedelta(days=age),failures=5)
    with pytest.raises(CommandError):
        call_command("cleanup_login_attempts",days=0)
    call_command("cleanup_login_attempts",days=2)
    assert set(LoginAttempt.objects.values_list("key",flat=True)) == {"recent","active"}


class EvaluationRace(TransactionTestCase):
    def test_complete_during_evaluation(self):
        if connection.vendor != "postgresql":
            self.skipTest("Requires PostgreSQL row locks")
        manager, supervisor = person("manager@audit.test","manager")
        _, employee = person("employee@audit.test","employee")
        employee.manager = supervisor
        employee.save()
        today = timezone.localdate()
        plan = DevelopmentPlan.objects.create(employee=employee,period_start=today,period_end=today,status="active")
        goal = DevelopmentGoal.objects.create(plan=plan,title="Goal")
        services.evaluate(goal,manager,"partial")
        services.evaluate(goal,manager,"achieved")
        started = Event()
        def evaluate():
            try:
                def observe_lock(execute, sql, params, many, context):
                    if "FOR UPDATE" in sql and "development_plans" in sql:
                        started.set()
                    return execute(sql, params, many, context)
                with connection.execute_wrapper(observe_lock):
                    services.evaluate(goal,manager,"partial")
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=1) as pool:
            with transaction.atomic():
                services.complete(plan.pk,manager)
                future = pool.submit(evaluate)
                assert started.wait(5)
            with self.assertRaises(ValidationError):
                future.result(timeout=10)
        plan.status = "active"
        plan.archived_at = timezone.now()
        plan.save()
        with self.assertRaises(ValidationError):
            services.evaluate(goal,manager,"partial")
        self.assertEqual(goal.evaluations.count(),2)


def test_mentoring_audit_and_rollback(client, scenario):
    from apps.competencies.models import Competency
    from apps.mentoring.models import MentorProfile
    d = scenario
    root = "/api/v1/mentoring/"
    client.force_login(d["mentor"])
    profile = root + "my-profile/"
    with transaction.atomic():
        assert client.patch(profile, {"capacity":2}, content_type="application/json").status_code == 200
        assert AuditEvent.objects.filter(action="mentor_profile_created").exists()
        transaction.set_rollback(True)
    assert not MentorProfile.objects.filter(employee=d["m"]).exists()
    assert not AuditEvent.objects.filter(action="mentor_profile_created").exists()
    for capacity in (2,3):
        assert client.patch(profile, {"capacity":capacity}, content_type="application/json").status_code == 200
    competency = Competency.objects.create(code="demo",name="Demo",type="skill")
    for level in (1,2):
        assert client.post(profile+"competencies/",{"competency":competency.pk,"proficiency_level":level},content_type="application/json").status_code == 201
    client.force_login(d["hr"])
    program = d["program"]
    program.status = "draft"
    program.save()
    prefix = root + f"programs/{program.pk}/"
    stage = client.post(prefix+"stages/",{"title":"Stage","stage_order":1},content_type="application/json")
    assert stage.status_code == 201, stage.content
    path = root + f"stages/{stage.json()['id']}/"
    assert client.patch(path,{"title":"Second"},content_type="application/json").status_code == 200
    assert client.delete(path).status_code == 204
    assert client.post(prefix+"participants/",{"employee":d["x"].pk,"role":"mentor"},content_type="application/json").status_code == 201
    assert list(AuditEvent.objects.order_by("pk").values_list("action",flat=True)) == [
        "mentor_profile_created","mentor_profile_updated","mentor_competency_created","mentor_competency_updated",
        "stage_created","stage_updated","stage_deleted","participant_created",
    ]
