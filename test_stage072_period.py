"""Assignment date-window enforcement and employee lookup permissions."""
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.utils import timezone
from apps.accounts.models import Employee
from apps.mentoring.models import MentoringPair, MentoringProgram
from apps.surveys.models import SurveyAssignment, SurveyQuestion, SurveyTemplate


def person(email, role):
    user = get_user_model().objects.create_user(email=email, password='Example-password-123')
    user.groups.add(Group.objects.get_or_create(name=role)[0])
    return user, Employee.objects.create(user=user, full_name=email)


@pytest.fixture
def data(db):
    hr, h = person('period-hr@example.test', 'hr')
    mentor, m = person('period-mentor@example.test', 'mentor')
    mentee, e = person('period-mentee@example.test', 'employee')
    stranger, x = person('period-stranger@example.test', 'employee')
    program = MentoringProgram.objects.create(
        title='Период', program_type='adaptation', start_date=timezone.localdate(), status='active'
    )
    pair = MentoringPair.objects.create(program=program, mentor=m, mentee=e, assigned_by=h)
    template = SurveyTemplate.objects.create(
        title='Оценка', purpose='Проверка', target_role='all', is_active=True, created_by=h
    )
    question = SurveyQuestion.objects.create(
        template=template, position=1, question_text='Оценка', answer_type='scale', scale_min=1, scale_max=5
    )
    return locals()


def assignment_payload(d, **kwargs):
    payload = {'template': d['template'].pk, 'respondent': d['e'].pk, 'phase': 'baseline',
               'program': d['program'].pk, 'pair': d['pair'].pk}
    payload.update(kwargs)
    return payload


def submit(client, d, assignment):
    return client.post('/api/v1/surveys/responses/', {
        'assignment': assignment, 'template': d['template'].pk, 'phase': 'baseline',
        'program': d['program'].pk, 'pair': d['pair'].pk,
        'answers': [{'question': d['question'].pk, 'numeric_answer': 3}],
    }, content_type='application/json')


@pytest.mark.django_db
def test_assignment_period_rejects_invalid_order(data, client):
    d = data
    client.force_login(d['hr'])
    now = timezone.now()
    response = client.post('/api/v1/surveys/assignments/', assignment_payload(
        d, starts_at=(now + timedelta(days=3)).isoformat(),
        due_at=(now + timedelta(days=2)).isoformat(),
    ), content_type='application/json')
    assert response.status_code == 400, response.content
    assert not SurveyAssignment.objects.exists()


@pytest.mark.django_db
def test_submission_not_before_start_or_after_end(data, client):
    d = data
    now = timezone.now()
    client.force_login(d['hr'])
    response = client.post('/api/v1/surveys/assignments/', assignment_payload(
        d, starts_at=(now + timedelta(days=1)).isoformat(),
        due_at=(now + timedelta(days=2)).isoformat(),
    ), content_type='application/json')
    assert response.status_code == 201, response.content
    aid = response.json()['id']
    client.force_login(d['mentee'])
    assert submit(client, d, aid).status_code == 400
    SurveyAssignment.objects.filter(pk=aid).update(
        starts_at=now - timedelta(days=2), due_at=now - timedelta(days=1)
    )
    assert submit(client, d, aid).status_code == 400
    assert SurveyAssignment.objects.get(pk=aid).status == 'pending'
    SurveyAssignment.objects.filter(pk=aid).update(
        starts_at=now - timedelta(days=1), due_at=now + timedelta(days=1)
    )
    assert submit(client, d, aid).status_code == 201


@pytest.mark.django_db
def test_employee_search_is_role_scoped(data, client):
    d = data
    url = '/api/v1/employees/search/?search=period-'
    client.force_login(d['stranger'])
    assert client.get(url).status_code == 403
    client.force_login(d['mentor'])
    result = client.get(url)
    assert result.status_code == 200
    assert [row['id'] for row in result.json()] == [d['e'].pk]
    client.force_login(d['hr'])
    result = client.get(url)
    assert result.status_code == 200
    assert len(result.json()) == 4
