import csv
import io
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.idp.models import DevelopmentActivity, DevelopmentGoal, DevelopmentPlan
from apps.mentoring.models import MentoringPair, MentoringProgram, MentoringSession, MentoringTask, ProgramParticipant
from apps.organization.models import Department
from apps.surveys.models import SurveyAssignment, SurveyTemplate
from tests.test_stage05_mentoring import domain, person

REPORT = "/api/v1/analytics/mentoring/"


@pytest.fixture
def report_data(domain):
    today = timezone.localdate()
    now = timezone.now()
    department = Department.objects.create(name="Обучение")
    domain["t"].department = department
    domain["t"].save(update_fields=["department"])
    program = domain["prog"]
    program.title = "  =CSV"
    program.save(update_fields=["title"])
    _, extra_mentor = person("report-other-mentor@example.test", "mentor")
    own = MentoringPair.objects.create(program=program, mentor=domain["m"], mentee=domain["t"], assigned_by=domain["h"])
    other = MentoringPair.objects.create(program=program, mentor=extra_mentor, mentee=domain["x"], assigned_by=domain["h"])
    plan = DevelopmentPlan.objects.create(employee=domain["t"], period_start=today, period_end=today)
    goal = DevelopmentGoal.objects.create(plan=plan, title="Цель", success_criteria="Критерии")
    DevelopmentActivity.objects.create(goal=goal, title="План", activity_type="practice", status="completed")
    MentoringTask.objects.create(pair=own, title="Готово", status="completed", goal=goal)
    MentoringTask.objects.create(pair=own, title="Просрочено", due_at=now - timedelta(days=1))
    MentoringTask.objects.create(pair=own, title="Без срока")
    MentoringTask.objects.create(pair=other, title="Чужое", status="review")
    for state in ("held", "scheduled", "cancelled"):
        MentoringSession.objects.create(pair=own, planned_at=now, status=state)
    MentoringSession.objects.create(pair=own, planned_at=now + timedelta(days=5), status="held")
    template = SurveyTemplate.objects.create(title="Диагностика", target_role="all", is_active=True)
    SurveyAssignment.objects.create(
        template=template, program=program, pair=own, respondent=domain["t"], assigned_by=domain["h"],
        phase="baseline", due_at=now - timedelta(days=1),
    )
    SurveyAssignment.objects.create(
        template=template, program=program, pair=other, respondent=domain["x"], assigned_by=domain["h"],
        phase="followup", status="completed",
    )
    ProgramParticipant.objects.create(program=program, employee=domain["t"], role="mentor")
    MentoringProgram.objects.create(title="Другая программа", start_date=today, program_type="adaptation", status="draft")
    return today, department


def test_report_counts_boundaries_and_csv(client, domain, report_data):
    today, department = report_data
    client.force_login(domain["hr"])
    filters = {"start": today.isoformat(), "end": today.isoformat(), "status": "active"}
    response = client.get(REPORT, filters)
    assert response.status_code == 200, response.content
    assert response.json()["count"] == 1
    row = response.json()["results"][0]
    assert row["participants"] == 2
    assert row["pairs"] == {"total": 2, "active": 2, "completed": 0, "cancelled": 0, "mentors": 2}
    assert row["active_load"] == {"1": 2}
    assert row["sessions"] == {"total": 3, "scheduled": 1, "held": 1, "cancelled": 1}
    assert row["held_percent"] == 50
    assert row["tasks"]["total"] == 4 and row["tasks"]["overdue"] == 1
    assert row["surveys"]["total"] == 2 and row["surveys"]["overdue"] == 1
    assert row["surveys"]["baseline"] == row["surveys"]["followup"] == 1
    assert row["plans"]["total"] == row["activities"]["completed"] == 1
    filtered = client.get(REPORT, {**filters, "department": department.pk}).json()["results"][0]
    assert filtered["tasks"]["total"] == 3
    assert filtered["surveys"]["total"] == 1
    response = client.get(REPORT + "export/", filters)
    assert response.status_code == 200
    raw = b"".join(response.streaming_content)
    assert raw.startswith(b"\xef\xbb\xbf")
    entries = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    assert len(entries) == 1
    assert entries[0]["Программа"] == "'  =CSV"
    assert entries[0]["Задания"] == str(row["tasks"]["total"])


def test_report_roles_restrict_json_and_export(client, domain, report_data):
    client.force_login(domain["mentor"])
    response = client.get(REPORT)
    assert response.status_code == 200, response.content
    assert response.json()["count"] == 1
    row = response.json()["results"][0]
    assert row["tasks"]["total"] == 3
    assert row["surveys"]["total"] == 1
    assert row["plans"]["total"] == 1 and row["activities"]["total"] == 0
    assert row["responsible"] is None
    assert client.get(REPORT, {"department": report_data[1].pk}).status_code == 403
    csv_response = client.get(REPORT + "export/")
    rows = list(csv.DictReader(io.StringIO(b"".join(csv_response.streaming_content).decode("utf-8-sig"))))
    assert rows[0]["Задания"] == "3"
    client.force_login(domain["mentee"])
    for url in (REPORT, REPORT + "export/", REPORT + "options/"):
        assert client.get(url).status_code == 403


def test_report_validates_dates_and_empty_rates(client, domain):
    client.force_login(domain["hr"])
    assert client.get(REPORT, {"start": "2026-11-10", "end": "2026-11-01"}).status_code == 400
    result = client.get(REPORT).json()["results"][0]
    assert result["held_percent"] is None
    assert result["mean_pair_days"] is None
