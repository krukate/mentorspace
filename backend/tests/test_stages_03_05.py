from datetime import date, timedelta
import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.utils import timezone
from apps.accounts.models import Employee
from apps.organization.models import Position
from apps.competencies.models import Competency, PositionCompetency, AssessmentSession, AssessmentScore
from apps.idp.models import DevelopmentPlan, DevelopmentGoal, DevelopmentActivity
from apps.mentoring.models import MentoringProgram, MentorProfile, ProgramParticipant, MentoringPair, MentoringTask, TaskSubmission
from apps.mentoring import services as mentor_services
from rest_framework.exceptions import ValidationError


def person(email, *roles, manager=None):
    user = get_user_model().objects.create_user(email=email, password='safe-password-123')
    if roles: user.groups.add(*Group.objects.filter(name__in=roles))
    employee = Employee.objects.create(user=user, full_name=email, manager=manager)
    return user, employee

@pytest.mark.django_db
def test_assessments_private_and_levels(client):
    boss, manager = person('boss@test.local','manager')
    worker, employee = person('worker@test.local','employee',manager=manager)
    other, outsider = person('other@test.local','employee')
    competency=Competency.objects.create(code='C1',name='Python',type='professional')
    position=Position.objects.create(name='Developer')
    employee.position=position;employee.save()
    PositionCompetency.objects.create(position=position,competency=competency,required_level=5)
    client.force_login(boss)
    url='/api/v1/assessments/'
    payload={'employee':employee.pk,'assessment_type':'manager','phase':'baseline','scores':[{'competency':competency.pk,'level':3}]}
    assert client.post(url,payload,content_type='application/json').status_code==201
    assert client.post(url,{**payload,'scores':[{'competency':competency.pk,'level':6}]},content_type='application/json').status_code==400
    assert client.post(url,{**payload,'scores':[{'competency':competency.pk,'level':0}]},content_type='application/json').status_code==400
    assert client.post(url,{**payload,'scores':[{'competency':competency.pk,'level':2},{'competency':competency.pk,'level':3}]},content_type='application/json').status_code==400
    assert client.get(f'/api/v1/employees/{employee.pk}/competency-gap/').json()['results'][0]['gap']==2
    client.force_login(other)
    assert client.get(f'/api/v1/employees/{employee.pk}/competency-gap/').status_code==404
    assert client.get(url).json()['count']==0
    assert client.post(url,payload,content_type='application/json').status_code==403
    client.force_login(worker)
    assert client.get(url).json()['count']==1

@pytest.mark.django_db
def test_idp_approval_snapshots_revision_and_return(client):
    boss, manager = person('boss-idp@test.local','manager')
    worker, employee = person('worker-idp@test.local','employee',manager=manager)
    other,_=person('other-idp@test.local','employee')
    plan=DevelopmentPlan.objects.create(employee=employee,period_start=date.today()-timedelta(days=60),period_end=date.today()-timedelta(days=1))
    goal=DevelopmentGoal.objects.create(plan=plan,title='Изучить Python',success_criteria='Сдать задачу')
    DevelopmentActivity.objects.create(goal=goal,title='Пройти курс',activity_type='course')
    client.force_login(other)
    assert client.get(f'/api/v1/plans/{plan.pk}/').status_code==404
    client.force_login(worker)
    assert client.post(f'/api/v1/plans/{plan.pk}/submit/').status_code==200
    assert client.patch(f'/api/v1/plans/{plan.pk}/',{'period_end':'2030-01-01'},content_type='application/json').status_code==403
    client.force_login(boss)
    assert client.post(f'/api/v1/plans/{plan.pk}/return/',{},content_type='application/json').status_code==400
    assert client.post(f'/api/v1/plans/{plan.pk}/approve/').status_code==403
    from apps.idp.models import DevelopmentPlanVersion
    DevelopmentPlanVersion.objects.create(plan=plan, version_no=1, approved_by=manager,
                                          snapshot={'goals':[{'title':goal.title}]})
    plan.status='active'
    plan.save(update_fields=['status'])
    assert plan.versions.count()==1
    assert plan.versions.first().snapshot['goals'][0]['title']=='Изучить Python'
    client.force_login(worker)
    assert client.post(f'/api/v1/plans/{plan.pk}/start-revision/').status_code==200
    assert client.patch(f'/api/v1/goals/{goal.pk}/',{'title':'Повторный курс'},content_type='application/json').status_code==200
    assert plan.versions.first().snapshot['goals'][0]['title']=='Изучить Python'
    assert client.post(f'/api/v1/plans/{plan.pk}/submit/').status_code==200
    client.force_login(boss)
    assert client.post(f'/api/v1/plans/{plan.pk}/return/',{'comment':'Добавить примеры'},content_type='application/json').status_code==200
    assert plan.versions.count()==1

@pytest.mark.django_db
def test_mentoring_capacity_attempts_and_independent_goal(client):
    hr, hr_employee=person('hr@demo.local','hr')
    mentor_user, mentor=person('mentor@demo.local','mentor')
    trainee_user, trainee=person('trainee@demo.local','employee')
    second_user, second=person('second@demo.local','employee')
    program=MentoringProgram.objects.create(title='Адаптация',program_type='adaptation',start_date=date.today(),status='active')
    profile=MentorProfile.objects.create(employee=mentor,capacity=1,is_available=True)
    for employee,role in [(mentor,'mentor'),(trainee,'mentee'),(second,'mentee')]:
        ProgramParticipant.objects.create(program=program,employee=employee,role=role,status='active')
    client.force_login(hr)
    assign='/api/v1/mentoring/pairs/assign/'
    data={'program_id':program.pk,'mentor_id':mentor.pk,'mentee_id':trainee.pk}
    assert client.post(assign,data,content_type='application/json').status_code==201
    assert client.post(assign,data,content_type='application/json').status_code==409
    assert client.post(assign,{**data,'mentee_id':second.pk},content_type='application/json').status_code==409
    assert client.post(assign,{**data,'mentor_id':trainee.pk},content_type='application/json').status_code==400
    pair=MentoringPair.objects.get(mentee=trainee)
    plan=DevelopmentPlan.objects.create(employee=trainee,period_start=date.today(),period_end=date.today()+timedelta(days=60),status='active')
    goal=DevelopmentGoal.objects.create(plan=plan,title='Компетенция',success_criteria='Пример',share_with_mentor=True)
    client.force_login(mentor_user)
    task_data={'title':'Кейс','description':'Сделать практику','goal':goal.pk}
    result=client.post(f'/api/v1/mentoring/pairs/{pair.pk}/tasks/',task_data,content_type='application/json')
    assert result.status_code==201
    task=MentoringTask.objects.get(pair=pair)
    client.force_login(trainee_user)
    assert client.post(f'/api/v1/mentoring/tasks/{task.pk}/submit/',{'result_text':'Версия 1'},content_type='application/json').status_code==201
    sub=TaskSubmission.objects.get(task=task)
    client.force_login(mentor_user)
    assert client.post(f'/api/v1/mentoring/submissions/{sub.pk}/review/',{'accepted':False},content_type='application/json').status_code==400
    assert client.post(f'/api/v1/mentoring/submissions/{sub.pk}/review/',{'accepted':False,'comment':'Исправить'},content_type='application/json').status_code==201
    client.force_login(trainee_user)
    assert client.post(f'/api/v1/mentoring/tasks/{task.pk}/submit/',{'result_text':'Версия 2'},content_type='application/json').status_code==201
    sub2=TaskSubmission.objects.get(task=task,attempt_no=2)
    client.force_login(mentor_user)
    assert client.post(f'/api/v1/mentoring/submissions/{sub2.pk}/review/',{'accepted':True},content_type='application/json').status_code==201
    goal.refresh_from_db()
    assert goal.status=='planned'
    assert not goal.evaluations.exists()
