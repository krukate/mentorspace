import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone

from apps.accounts.models import User
from apps.communications.models import Notification
from apps.idp.models import DevelopmentGoal, DevelopmentPlan
from apps.mentoring.models import MentoringPair
from apps.surveys.models import SurveyAccessGrant, SurveyAssignment
from tests.test_stage05_mentoring import domain, person, post


@pytest.mark.django_db
def test_demo_account_seed_preserves_existing_passwords_and_rejects_collisions(settings, monkeypatch):
    settings.DEBUG = True
    settings.SETTINGS_MODULE = 'config.settings.dev'
    monkeypatch.setenv('DEMO_PASSWORD', 'Initial-demo-passphrase-test-374!')
    foreign = User.objects.create_user('manager@workflow.demo.local', 'Existing-password-for-test!')
    with pytest.raises(CommandError, match='занят'):
        call_command('seed_workflow_demo')
    assert User.objects.filter(email__endswith='@workflow.demo.local').count() == 1
    foreign.delete()
    call_command('seed_workflow_demo')
    user = User.objects.get(email='mentor@workflow.demo.local')
    monkeypatch.setenv('DEMO_PASSWORD', 'Another-demo-passphrase-test-519!')
    call_command('seed_workflow_demo')
    user.refresh_from_db()
    assert User.objects.filter(email__endswith='@workflow.demo.local').count() == 4
    assert user.check_password('Initial-demo-passphrase-test-374!')
    assert user.employee.mentor_profile.is_available


def test_admin_creates_login_password_and_roles_in_one_request(client, domain):
    admin, _ = person('demo-account-admin@example.test', 'admin')
    url = '/api/v1/administration/employees/'
    payload = {
        'email': 'new-mentor@example.test', 'full_name': 'Демо наставник',
        'roles': ['employee', 'mentor'], 'temporary_password': 'Temp-phrase-for-test-348!',
    }
    client.force_login(domain['hr'])
    assert post(client, url, payload).status_code == 403
    client.force_login(admin)
    assert post(client, url, {**payload, 'temporary_password': '123'}).status_code == 400
    response = post(client, url, payload)
    assert response.status_code == 201, response.content
    assert 'no-store' in response['Cache-Control'].split(', ')
    assert response.json()['roles'] == ['employee', 'mentor']
    account = User.objects.get(email=payload['email'])
    assert account.must_change_password and account.check_password(payload['temporary_password'])


def test_feedback_is_published_once_and_each_recipient_has_private_result(client, domain):
    manager, manager_employee = person('demo-manager@example.test', 'manager')
    mentee = domain['t']
    mentee.manager = manager_employee
    mentee.save(update_fields=['manager'])
    pair = MentoringPair.objects.create(
        program=domain['prog'], mentor=domain['m'], mentee=mentee, assigned_by=domain['h'],
    )
    today = timezone.localdate()
    plan = DevelopmentPlan.objects.create(employee=mentee, period_start=today, period_end=today, status='active')
    goal = DevelopmentGoal.objects.create(plan=plan, title='Цель', success_criteria='Результат', share_with_mentor=True)
    conversation = f'/api/v1/plans/{plan.pk}/conversation/'
    outcome = f'/api/v1/plans/{plan.pk}/mentoring-outcome/'
    client.force_login(mentee.user)
    message = post(client, conversation, {'text': 'Задание готово к проверке.'})
    assert message.status_code == 201, message.content
    assert not Notification.objects.filter(recipient=manager_employee, kind='plan_message_received').exists()
    client.force_login(manager)
    assert client.get('/api/v1/chats/').json()[0]['unread'] == 1
    assert post(client, conversation + 'read/', {'ids': [message.json()['id']]}).json()['updated'] == 1
    assert client.get('/api/v1/chats/').json()[0]['unread'] == 0
    assert client.get(conversation).json()['results'][0]['text'] == 'Задание готово к проверке.'
    assert post(client, conversation, {'text': 'Спасибо, ознакомлюсь.'}).status_code == 201
    client.force_login(domain['hr'])
    assert client.get(conversation).status_code == 403

    client.force_login(domain['mentor'])
    response = post(client, f'/api/v1/mentoring/pairs/{pair.pk}/tasks/', {
        'title': 'Практическое задание', 'description': 'Показать результат', 'goal': goal.pk,
    })
    assert response.status_code == 201, response.content
    assert response.json()['plan_id'] == plan.pk
    task_id = response.json()['id']
    publish = f'/api/v1/surveys/tasks/{task_id}/feedback/'
    assert post(client, publish).status_code == 403
    client.force_login(domain['hr'])
    assert post(client, publish).status_code == 400
    client.force_login(mentee.user)
    submission = post(client, f'/api/v1/mentoring/tasks/{task_id}/submit/', {'result_text': 'Подготовил результат'})
    assert submission.status_code == 201, submission.content
    client.force_login(domain['mentor'])
    assert post(client, f'/api/v1/mentoring/submissions/{submission.json()["id"]}/review/', {'accepted': True}).status_code == 201
    client.force_login(domain['hr'])
    for _ in range(2):
        response = post(client, publish)
        assert response.status_code == 200, response.content
        assert len(response.json()) == 2
    assignments = list(SurveyAssignment.objects.filter(feedback_task_id=task_id).select_related('template', 'respondent__user'))
    assert {a.template.feedback_role for a in assignments} == {'mentor', 'mentee'}
    assert len(assignments) == 2
    assert Notification.objects.filter(kind='survey_assigned', source_id__in=[assignment.pk for assignment in assignments]).count() == 2

    results = {}
    for assignment in assignments:
        client.force_login(assignment.respondent.user)
        inbox = client.get('/api/v1/surveys/assignments/').json()['results']
        assert [entry['id'] for entry in inbox] == [assignment.pk]
        response = post(client, '/api/v1/surveys/responses/', {
            'assignment': assignment.pk, 'template': assignment.template_id,
            'phase': 'baseline', 'program': pair.program_id, 'pair': pair.pk,
            'answers': [
                {'question': question.pk, 'numeric_answer': 4} if question.answer_type == 'scale'
                else {'question': question.pk, 'text_answer': 'Полезная практика'}
                for question in assignment.template.questions.all()
            ],
        })
        assert response.status_code == 201, response.content
        results[assignment.respondent_id] = response.json()['id']

    SurveyAccessGrant.objects.create(grantee=mentee, respondent=domain['m'], granted_by=domain['h'], pair=pair)
    client.force_login(mentee.user)
    assert client.get(f'/api/v1/surveys/responses/{results[domain["m"].pk]}/').status_code == 404
    summary = client.get(outcome).json()['tasks'][0]
    assert summary['status'] == 'completed'
    assert all(item['status'] == 'completed' for item in summary['feedback'])
    assert {item['response'] for item in summary['feedback']} == {results[mentee.pk], None}
    client.force_login(manager)
    assert all(item['response'] is None for item in client.get(outcome).json()['tasks'][0]['feedback'])
    assert client.get(f'/api/v1/surveys/responses/{results[mentee.pk]}/').status_code == 404


@pytest.mark.parametrize("hr_draft", [True, False])
def test_scheduled_pair_plan_approval_and_delivery(client, domain, hr_draft):
    from datetime import timedelta
    from apps.idp.models import DevelopmentActivity
    from apps.mentoring.models import MentoringTask

    prog = domain['prog']
    prog.status = 'draft'
    prog.save()
    now = timezone.now()
    dates = {"period_start": now.date().isoformat(), "period_end": (now.date()+timedelta(days=3)).isoformat()}
    base = '/api/v1/mentoring/pairs/'
    assignment = {"program_id": prog.pk, "mentor_id": domain['m'].pk, "mentee_id": domain['x'].pk}
    client.force_login(domain['hr'])
    assert post(client, base+'assign/', {**assignment,"publish_at":now.isoformat()}).status_code == 400
    body = {**assignment, "publish_at":(now+timedelta(days=1)).isoformat()}
    if hr_draft:
        body['plan'] = dates
    response = post(client, base+'assign/', body)
    assert response.status_code == 201, response.content
    pair = MentoringPair.objects.get(pk=response.json()['id'])
    assert pair.status == 'planned'
    pair_path = f'{base}{pair.pk}/'
    assert post(client, base+'assign/', {**assignment, "draft_id":pair.pk, "mentee_id":domain['t'].pk}).status_code == 201
    assert Notification.objects.filter(kind='pair_assigned').count() == 0
    client.force_login(domain['mentor'])
    assert client.get(pair_path).status_code == 404
    assert client.get('/api/v1/chats/').json() == []
    if hr_draft:
        assert client.get(f'/api/v1/plans/{pair.development_plan.pk}/').status_code == 404
    prog.publish_pairs_at = now
    prog.save(update_fields=['publish_pairs_at'])
    client.force_login(domain['hr'])
    assert post(client, base+'assign/', {**assignment,"draft_id":pair.pk}).status_code == 400
    call_command('publish_pairs')
    call_command('publish_pairs')
    assert Notification.objects.filter(kind='pair_assigned').count() == 2
    assert not Notification.objects.filter(recipient=domain['x']).exists()

    client.force_login(domain['mentor'])
    if not hr_draft:
        assert post(client, pair_path+'plan/', dates).status_code == 201
    assert post(client, pair_path+'plan/', dates).status_code == 409
    plan = DevelopmentPlan.objects.get(pair=pair)
    assert plan.employee == domain['t']
    path = f'/api/v1/plans/{plan.pk}/'
    goal = post(client, path+'goals/', {"title":"Отчёт", "success_criteria":"Данные внесены"})
    assert goal.status_code == 201
    action = post(client, f"/api/v1/goals/{goal.json()['id']}/activities/", {"title":"Заполнить отчёт", "activity_type":"practice"})
    assert action.status_code == 201
    client.force_login(domain['hr'])
    assert post(client, path+'approve/').status_code == 403
    client.force_login(domain['mentee'])
    assert client.get(path).status_code == 404
    client.force_login(domain['mentor'])
    assert post(client, path+'approve/').status_code == 403
    manager, supervisor = person('reviewer@example.test', 'manager')
    domain['t'].manager = supervisor
    domain['t'].save()
    assert post(client, path+'submit/').status_code == 200
    assert not MentoringTask.objects.filter(pair=pair).exists()
    assert Notification.objects.filter(recipient=supervisor, kind='plan_review_requested').exists()
    client.force_login(domain['mentee'])
    assert client.get(path).status_code == 404
    client.force_login(manager)
    assert post(client, path+'approve/').status_code == 200
    assert post(client, path+'approve/').status_code == 400
    assert plan.versions.count() == 1
    assert plan.versions.get().approved_by == supervisor
    assert plan.versions.get().snapshot['goals'][0]['activities'][0]['title'] == 'Заполнить отчёт'
    task = MentoringTask.objects.get(pair=pair)
    client.force_login(domain['mentee'])
    assert client.get(path).json()['status'] == 'active'
    assert post(client, path+'goals/', {"title":"Своя", "success_criteria":"Нет"}).status_code == 403
    assert post(client, f'/api/v1/activities/{task.activity_id}/complete/', {"result_summary":"Ок"}).status_code == 400
    attempt = post(client, f'/api/v1/mentoring/tasks/{task.pk}/submit/', {"result_text":"Готово"})
    assert attempt.status_code == 201
    client.force_login(domain['mentor'])
    assert post(client, f"/api/v1/mentoring/submissions/{attempt.json()['id']}/review/", {"accepted":True}).status_code == 201
    assert DevelopmentActivity.objects.get(pk=task.activity_id).progress == 100
