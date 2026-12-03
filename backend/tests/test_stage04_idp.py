"""Stage 04: API object scope, lifecycle, progress and demo seed safety."""
from datetime import timedelta
import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone
from apps.accounts.models import Employee
from apps.competencies.models import Competency
from apps.idp.models import DevelopmentPlan, DevelopmentGoal, DevelopmentActivity, ActivityProgressEvent, PlanStatusEvent


def actor(email, role, manager=None):
    user = get_user_model().objects.create_user(email=email, password='NotDemo-12345!')
    user.groups.add(Group.objects.get_or_create(name=role)[0])
    profile = Employee.objects.create(user=user, full_name=email, manager=manager)
    return user, profile

def setup_plan():
    manager, manager_employee = actor('manager04@example.local', 'manager')
    employee, person = actor('employee04@example.local', 'employee', manager_employee)
    outsider, other = actor('other04@example.local', 'employee')
    day = timezone.localdate()
    plan = DevelopmentPlan.objects.create(employee=person, period_start=day, period_end=day+timedelta(days=60))
    return manager, employee, outsider, person, plan

@pytest.mark.django_db
def test_plan_creation_edit_filter_pagination_archive_and_foreign_access(client):
    manager, employee, outsider, profile, plan = setup_plan()
    client.force_login(employee)
    url='/api/v1/plans/'
    assert client.post(url, {'period_start':'2027-01-01','period_end':'2027-04-01'}, content_type='application/json').status_code == 405
    created = DevelopmentPlan.objects.create(employee=profile, period_start='2027-01-01', period_end='2027-04-01')
    assert created.employee==profile and created.status=='draft'
    assert client.patch(f'{url}{created.pk}/',{'period_end':'2027-05-01'},content_type='application/json').status_code==200
    assert client.get(url+'?status=draft&page_size=1').json()['count']==2
    assert len(client.get(url+'?status=draft&page_size=1').json()['results'])==1
    assert client.get(url+'?status=invalid').status_code==400
    assert client.post(f'{url}{created.pk}/archive/').status_code==200
    assert client.get(url).json()['count']==1
    assert client.get(url+'?archived=true').json()['count']==1
    assert client.patch(f'{url}{created.pk}/',{'period_start':'2027-01-02'},content_type='application/json').status_code==403
    client.force_login(outsider)
    assert client.get(f'{url}{plan.pk}/').status_code==404
    assert client.get(f'{url}{plan.pk}/versions/').status_code==404
    assert client.patch(f'{url}{plan.pk}/',{'period_end':'2027-09-01'},content_type='application/json').status_code==404
    client.force_login(manager)
    assert client.get(url).json()['count']==1
    assert client.patch(f'{url}{plan.pk}/',{'period_end':'2027-09-01'},content_type='application/json').status_code==403

@pytest.mark.django_db
def test_unified_plan_list_filters_direct_reports_and_overdue_before_pagination(client):
    manager, employee, outsider, profile, plan = setup_plan()
    plan.status = 'pending_approval'
    plan.save(update_fields=['status'])
    dates = {'period_start': plan.period_start, 'period_end': plan.period_end}
    own = DevelopmentPlan.objects.create(employee=manager.employee, **dates)
    foreign = DevelopmentPlan.objects.create(employee=outsider.employee, status='pending_approval', **dates)
    finished = DevelopmentPlan.objects.create(employee=profile, status='pending_approval', **dates)
    for candidate, status in ((plan, 'in_progress'), (foreign, 'in_progress'), (finished, 'completed')):
        goal = DevelopmentGoal.objects.create(plan=candidate, title='Цель', success_criteria='Критерий')
        DevelopmentActivity.objects.create(
            goal=goal, title='Мероприятие', activity_type='practice',
            due_at=timezone.localdate() - timedelta(days=1), status=status,
        )

    url = '/api/v1/plans/'
    client.force_login(manager)
    response = client.get(url, {'scope': 'reports', 'status': 'pending_approval', 'overdue': 'true', 'page_size': 1})
    assert response.status_code == 200
    assert response.json()['count'] == 1
    assert response.json()['results'][0]['id'] == plan.pk
    assert response.json()['results'][0]['employee_name'] == profile.full_name
    assert client.get(url, {'scope': 'mine'}).json()['results'][0]['id'] == own.pk
    client.force_login(employee)
    assert client.get(url, {'scope': 'reports'}).status_code == 403
    assert client.get(url, {'scope': 'all', 'overdue': 'true'}).json()['count'] == 1


@pytest.mark.django_db
def test_goal_competency_validation_and_deadlines(client):
    manager, employee, outsider, profile, plan=setup_plan()
    competency=Competency.objects.create(code='TEST-04',name='Python',type='professional')
    client.force_login(employee)
    endpoint=f'/api/v1/plans/{plan.pk}/goals/'
    data={'title':'Развить Python','success_criteria':'Сдать упражнение','target_level':4}
    assert client.post(endpoint,data,content_type='application/json').status_code==400
    assert client.post(endpoint,{**data,'competency':competency.pk,'target_level':6},content_type='application/json').status_code==400
    result=client.post(endpoint,{**data,'competency':competency.pk,'priority':1},content_type='application/json')
    assert result.status_code==201
    goal_id=result.json()['id']
    assert client.patch(f'/api/v1/goals/{goal_id}/',{'target_level':5},content_type='application/json').status_code==200
    date_out=(timezone.localdate()+timedelta(days=100)).isoformat()
    assert client.post(f'/api/v1/goals/{goal_id}/activities/',{'title':'Сделать задание','activity_type':'practice','due_at':date_out},content_type='application/json').status_code==400
    act=client.post(f'/api/v1/goals/{goal_id}/activities/',{'title':'Сделать задание','activity_type':'practice','responsible':profile.pk},content_type='application/json')
    assert act.status_code==201
    assert client.patch(f'/api/v1/activities/{act.json()["id"]}/',{'title':'Сделать две задачи'},content_type='application/json').status_code==200
    client.force_login(outsider)
    assert client.get(f'/api/v1/goals/{goal_id}/').status_code==404
    assert client.get(f'/api/v1/activities/{act.json()["id"]}/').status_code==404

@pytest.mark.django_db
def test_activity_progress_history_transitions_and_independent_goal_evaluation(client):
    manager, employee, outsider, profile, plan=setup_plan()
    goal=DevelopmentGoal.objects.create(plan=plan,title='Компетенция',success_criteria='Решить задачу')
    act=DevelopmentActivity.objects.create(goal=goal,title='Практика',activity_type='practice',responsible=profile)
    plan.status='active';plan.save()
    progress=f'/api/v1/activities/{act.pk}/progress/'
    client.force_login(employee)
    assert client.post(progress,{'status':'completed','progress':50,'result_summary':'Результат'},content_type='application/json').status_code==400
    assert client.post(progress,{'status':'in_progress','progress':101},content_type='application/json').status_code==400
    assert client.post(progress,{'status':'in_progress','progress':40,'comment':'Начало'},content_type='application/json').status_code==200
    assert client.post(progress,{'status':'planned','progress':20},content_type='application/json').status_code==400
    assert client.post(progress,{'status':'completed','progress':100,'result_summary':'Работа выполнена'},content_type='application/json').status_code==200
    assert client.post(progress,{'status':'in_progress','progress':100},content_type='application/json').status_code==400
    assert ActivityProgressEvent.objects.filter(activity=act).count()==2
    detail=client.get(f'/api/v1/plans/{plan.pk}/').json()
    assert detail['progress']==100 and detail['activity_count']==1
    assert goal.evaluations.count()==0
    client.force_login(outsider)
    assert client.post(progress,{'status':'completed','progress':100},content_type='application/json').status_code==404
    client.force_login(manager)
    assert client.post(f'/api/v1/goals/{goal.pk}/evaluate/',{'result':'achieved'},content_type='application/json').status_code==201

@pytest.mark.django_db
def test_legacy_plan_return_and_archive_restrictions(client):
    manager, employee, outsider, profile, plan=setup_plan()
    goal=DevelopmentGoal.objects.create(plan=plan,title='Цель',success_criteria='Доказательство')
    DevelopmentActivity.objects.create(goal=goal,title='Действие',activity_type='practice')
    client.force_login(employee)
    assert client.post(f'/api/v1/plans/{plan.pk}/submit/').status_code==200
    assert client.patch(f'/api/v1/goals/{goal.pk}/',{'title':'Нельзя'},content_type='application/json').status_code==403
    assert client.post(f'/api/v1/plans/{plan.pk}/archive/').status_code==400
    client.force_login(manager)
    assert client.post(f'/api/v1/plans/{plan.pk}/return/',{}).status_code==400
    assert client.post(f'/api/v1/plans/{plan.pk}/approve/').status_code==403
    assert plan.versions.count()==0
    assert PlanStatusEvent.objects.filter(plan=plan).count()==1
    assert client.post(f'/api/v1/plans/{plan.pk}/return/',{'comment':'Уточнить'},content_type='application/json').status_code==200
    plan.refresh_from_db()
    assert plan.status=='revision'

@pytest.mark.django_db
def test_demo_command_protects_non_demo_account(settings, monkeypatch):
    settings.DEBUG=True
    settings.SETTINGS_MODULE='config.settings.dev'
    monkeypatch.setenv('DEMO_PASSWORD','Test1234!')
    get_user_model().objects.create_user(email='hr@demo.local',password='real-existing-password')
    with pytest.raises(CommandError):
        call_command('seed_idp_demo')
    user=get_user_model().objects.get(email='hr@demo.local')
    assert user.check_password('real-existing-password')

@pytest.mark.django_db
def test_seed_idp_demo_is_idempotent(settings, monkeypatch):
    settings.DEBUG = True
    settings.SETTINGS_MODULE = 'config.settings.dev'
    monkeypatch.setenv('DEMO_PASSWORD', 'Test1234!')
    call_command('seed_idp_demo', verbosity=0)
    before = (DevelopmentPlan.objects.count(), DevelopmentGoal.objects.count(), DevelopmentActivity.objects.count())
    call_command('seed_idp_demo', verbosity=0)
    assert (DevelopmentPlan.objects.count(), DevelopmentGoal.objects.count(), DevelopmentActivity.objects.count()) == before
    user = get_user_model().objects.get(email='employee@demo.local')
    assert user.check_password('Test1234!')

@pytest.mark.django_db
def test_foreign_employee_not_allowed_to_track_progress(client):
    manager, employee, outsider, profile, plan=setup_plan()
    goal=DevelopmentGoal.objects.create(plan=plan,title='Изучить язык',success_criteria='Сделать кейс')
    activity=DevelopmentActivity.objects.create(goal=goal,title='Применить знания',activity_type='practice')
    plan.status='active';plan.save()
    client.force_login(outsider)
    assert client.get('/api/v1/my-development-activities/').json()['count']==0
    assert client.get(f'/api/v1/activities/{activity.pk}/').status_code==404
    assert client.post(f'/api/v1/activities/{activity.pk}/progress/',{'status':'in_progress','progress':50},content_type='application/json').status_code==404
