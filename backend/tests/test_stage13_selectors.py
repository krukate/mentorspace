from django.utils import timezone

from apps.idp.models import DevelopmentActivity, DevelopmentGoal, DevelopmentPlan
from apps.mentoring.models import MentoringPair, MentoringProgram, MentoringTask, ProgramParticipant
from tests.test_stage05_mentoring import domain, person, post


def test_assignment_options_limit_manager_to_direct_reports(client, domain):
    manager, profile = person("stage13-manager@example.test", "manager")
    domain["t"].manager = profile
    domain["t"].save(update_fields=["manager"])
    ProgramParticipant.objects.create(program=domain["prog"], employee=domain["x"], role="mentee")
    path = f"/api/v1/mentoring/programs/{domain['prog'].pk}/assignment-mentees/"
    client.force_login(manager)
    assert client.get(path).json() == [{"id": domain["t"].pk, "full_name": domain["t"].full_name}]
    assert client.get("/api/v1/employees/search/?scope=assessments").json()[0]["id"] == domain["t"].pk
    assert client.get("/api/v1/employees/search/").status_code == 403
    client.force_login(domain["mentor"])
    assert client.get(path).status_code == 403
    assert client.get("/api/v1/employees/search/?scope=assessments").status_code == 403
    client.force_login(domain["hr"])
    assert {row["id"] for row in client.get(path).json()} == {domain[key].pk for key in ("h", "m", "t", "x")} | {profile.pk}
    assert client.get("/api/v1/mentoring/candidates/?program_id=bogus&mentee_id=1").status_code == 400


def test_manager_can_create_pair_in_new_program_without_manual_enrollment(client, domain):
    manager, profile = person("new-program-manager@example.test", "manager")
    mentee = domain["t"]
    mentee.manager = profile
    mentee.save(update_fields=["manager"])
    program = MentoringProgram.objects.create(
        title="Новая", program_type="adaptation", start_date=timezone.localdate(), status="active",
    )
    client.force_login(manager)
    programs = client.get("/api/v1/mentoring/assignment-programs/").json()
    assert {"id": program.pk, "title": program.title, "code": program.code, "status":"active", "publish_pairs_at":None} in programs
    path = f"/api/v1/mentoring/programs/{program.pk}/assignment-mentees/"
    assert client.get(path).json() == [{"id": mentee.pk, "full_name": mentee.full_name}]
    candidates = "/api/v1/mentoring/candidates/"
    assert client.get(candidates, {"program_id": program.pk, "mentee_id": domain["x"].pk}).status_code == 403
    assert client.get(candidates, {"program_id": program.pk, "mentee_id": mentee.pk}).json()[0]["employee"] == domain["m"].pk
    response = post(client, "/api/v1/mentoring/pairs/assign/", {
        "program_id": program.pk, "mentee_id": mentee.pk, "mentor_id": domain["m"].pk,
    })
    assert response.status_code == 201, response.content
    assert set(program.participants.values_list("employee_id", "role")) == {
        (mentee.pk, "mentee"), (domain["m"].pk, "mentor"),
    }
    assert client.get(path).json() == []


def test_pair_options_show_only_shared_or_linked_approved_titles(client, domain):
    pair = MentoringPair.objects.create(
        program=domain["prog"], mentor=domain["m"], mentee=domain["t"], assigned_by=domain["h"],
    )
    today = timezone.localdate()
    plan = DevelopmentPlan.objects.create(employee=domain["t"], period_start=today, period_end=today, status="active")
    private = DevelopmentGoal.objects.create(plan=plan, title="Личная цель", success_criteria="Личный критерий")
    shared = DevelopmentGoal.objects.create(
        plan=plan, title="Общая цель", success_criteria="Приватный критерий", share_with_mentor=True,
    )
    activity = DevelopmentActivity.objects.create(goal=shared, title="Практика", activity_type="practice")
    base = f"/api/v1/mentoring/pairs/{pair.pk}/"
    client.force_login(domain["hr"])
    assert client.get(base + "task-options/").status_code == 403
    client.force_login(domain["mentor"])
    options = client.get(base + "task-options/").json()
    assert options["goals"] == [{"id": shared.pk, "title": shared.title}]
    assert options["activities"] == [{"id": activity.pk, "title": activity.title, "goal__title": shared.title}]
    payload = {"title": "Связано", "description": "Задача", "goal": private.pk}
    assert post(client, base + "tasks/", payload).status_code == 400
    assert post(client, base + "tasks/", {**payload, "goal": shared.pk}).status_code == 201
    MentoringTask.objects.create(pair=pair, title="Ранее связанная задача", description="История", goal=private)
    assert {row["id"] for row in client.get(base + "task-options/").json()["goals"]} == {shared.pk, private.pk}
