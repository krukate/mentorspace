"""Stage 05 API regression scenarios; require Django+PostgreSQL to execute."""
from datetime import timedelta
import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.utils import timezone
from apps.accounts.models import Employee
from apps.competencies.models import Competency
from apps.idp.models import DevelopmentPlan, DevelopmentGoal, DevelopmentActivity
from apps.mentoring.models import (MentoringProgram, ProgramStage, MentorProfile, ProgramParticipant,
                                  MentoringPair, MentoringTask, TaskSubmission, TaskReview, MentoringEvent)


def person(email,role,manager=None):
    u=get_user_model().objects.create_user(email=email,password='example-strong-123')
    u.groups.add(Group.objects.get_or_create(name=role)[0])
    return u,Employee.objects.create(user=u,full_name=email,manager=manager)

@pytest.fixture
def domain(db):
    hr,h=person('hr-stage5@test.local','hr')
    mentor,m=person('mentor-stage5@test.local','mentor')
    mentee,t=person('mentee-stage5@test.local','employee')
    stranger,x=person('stranger-stage5@test.local','employee')
    prog=MentoringProgram.objects.create(title='Новая программа',program_type='adaptation',start_date=timezone.localdate(),status='active')
    stage=ProgramStage.objects.create(program=prog,stage_order=1,title='Первая встреча')
    MentorProfile.objects.create(employee=m,capacity=1,is_available=True)
    for emp,role in [(m,'mentor'),(t,'mentee')]:
        ProgramParticipant.objects.create(program=prog,employee=emp,role=role)
    return dict(hr=hr,h=h,mentor=mentor,m=m,mentee=mentee,t=t,stranger=stranger,x=x,prog=prog,stage=stage)

def post(client,path,data=None): return client.post(path,data or {},content_type='application/json')

@pytest.mark.django_db
def test_program_transitions_and_ownership(client,domain):
    d=domain;client.force_login(d['stranger'])
    assert client.get(f"/api/v1/mentoring/programs/{d['prog'].pk}/").status_code==404
    assert post(client,'/api/v1/mentoring/programs/',{'title':'Чужая','program_type':'adaptation','start_date':'2027-01-01'}).status_code==403
    client.force_login(d['hr'])
    response=post(client,'/api/v1/mentoring/programs/',{'title':'Курс','program_type':'adaptation','start_date':'2027-01-01'})
    assert response.status_code==201
    program_id=response.json()['id']
    assert post(client,f'/api/v1/mentoring/programs/{program_id}/finish/').status_code==409
    assert post(client,f'/api/v1/mentoring/programs/{program_id}/start/').status_code==200
    assert post(client,f'/api/v1/mentoring/programs/{program_id}/start/').status_code==409
    assert post(client,f'/api/v1/mentoring/programs/{program_id}/finish/').status_code==200
    assert client.patch(f'/api/v1/mentoring/programs/{program_id}/',{'title':'Нельзя'},content_type='application/json').status_code==400


def test_program_code_defaults_and_supports_manual_selection(client, domain):
    client.force_login(domain["hr"])
    url = "/api/v1/mentoring/programs/"
    payload = {"title": "Программа", "program_type": "adaptation", "start_date": "2027-01-01"}
    automatic = post(client, url, payload)
    assert automatic.status_code == 201 and automatic.json()["code"].startswith("MP-")
    manual = post(client, url, {**payload, "code": "adapt-27"})
    assert manual.status_code == 201 and manual.json()["code"] == "ADAPT-27"
    assert post(client, url, {**payload, "code": "ADAPT-27"}).status_code == 400
    assert post(client, url, {**payload, "code": "invalid space"}).status_code == 400
    details = f"{url}{manual.json()['id']}/"
    assert client.patch(details, {"code": "new-27"}, content_type="application/json").json()["code"] == "NEW-27"
    assert client.get(url, {"search": "new-27"}).json()["results"][0]["id"] == manual.json()["id"]

@pytest.mark.django_db
def test_assignment_capacity_pair_history_and_object_permissions(client,domain):
    d=domain;client.force_login(d['hr'])
    payload={'program_id':d['prog'].pk,'mentor_id':d['m'].pk,'mentee_id':d['t'].pk}
    response=post(client,'/api/v1/mentoring/pairs/assign/',payload)
    assert response.status_code==201
    pair_id=response.json()['id']
    assert post(client,'/api/v1/mentoring/pairs/assign/',payload).status_code==409
    assert MentoringEvent.objects.filter(pair_id=pair_id,event_type='pair_assigned').exists()
    client.force_login(d['stranger'])
    assert client.get(f'/api/v1/mentoring/pairs/{pair_id}/').status_code==404
    assert client.get(f'/api/v1/mentoring/pairs/{pair_id}/summary/').status_code==404
    assert client.get(f'/api/v1/mentoring/pairs/{pair_id}/idp/').status_code==404
    assert client.get(f'/api/v1/mentoring/pairs/{pair_id}/events/').status_code==404
    client.force_login(d['hr'])
    assert post(client,f'/api/v1/mentoring/pairs/{pair_id}/complete/',{'reason':'Этап пройден'}).status_code==200
    assert MentoringPair.objects.get(pk=pair_id).status=='completed'

@pytest.mark.django_db
def test_session_stage_task_revisions_and_idp(client,domain):
    d=domain;client.force_login(d['hr'])
    pair_id=post(client,'/api/v1/mentoring/pairs/assign/',{'program_id':d['prog'].pk,'mentor_id':d['m'].pk,'mentee_id':d['t'].pk}).json()['id']
    pair=MentoringPair.objects.get(pk=pair_id)
    plan=DevelopmentPlan.objects.create(employee=d['t'],period_start=timezone.localdate(),period_end=timezone.localdate()+timedelta(days=60),status='active')
    comp=Competency.objects.create(code='STAGE05_TEST',name='Навык',type='professional')
    goal=DevelopmentGoal.objects.create(plan=plan,competency=comp,title='Развитие',success_criteria='Проверить результат',share_with_mentor=True)
    activity=DevelopmentActivity.objects.create(goal=goal,title='Практика',activity_type='practice')
    client.force_login(d['mentor'])
    when=(timezone.now()+timedelta(days=1)).isoformat()
    session=post(client,f'/api/v1/mentoring/pairs/{pair_id}/sessions/',{'planned_at':when,'topic':'Встреча','agenda':'Практика'}).json()
    assert session['status']=='scheduled'
    assert client.patch(f"/api/v1/mentoring/sessions/{session['id']}/",{'topic':'Повторная встреча'},content_type='application/json').status_code==200
    assert post(client,f"/api/v1/mentoring/sessions/{session['id']}/hold/",{'outcome_summary':'Результат'}).status_code==200
    assert post(client,f"/api/v1/mentoring/sessions/{session['id']}/cancel/").status_code==403
    stage_id=pair.pair_stages.first().pk
    assert post(client,f'/api/v1/mentoring/pair-stages/{stage_id}/transition/',{'status':'completed'}).status_code==409
    assert post(client,f'/api/v1/mentoring/pair-stages/{stage_id}/transition/',{'status':'in_progress'}).status_code==200
    assert post(client,f'/api/v1/mentoring/pair-stages/{stage_id}/transition/',{'status':'completed'}).status_code==200
    url=f'/api/v1/mentoring/pairs/{pair_id}/tasks/'
    assert post(client,url,{'title':'Неверно','description':'Оба поля','goal':goal.pk,'activity':activity.pk}).status_code==400
    task=post(client,url,{'title':'Код','description':'Написать код','activity':activity.pk})
    assert task.status_code==201
    task_id=task.json()['id']
    assert len(client.get(f'/api/v1/mentoring/pairs/{pair_id}/idp/').json())==1
    client.force_login(d['mentee'])
    first=post(client,f'/api/v1/mentoring/tasks/{task_id}/submit/',{'result_text':'Черновик'})
    assert first.status_code==201
    assert post(client,f'/api/v1/mentoring/tasks/{task_id}/submit/',{'result_text':'Дубль'}).status_code==400
    client.force_login(d['mentor'])
    first_id=first.json()['id']
    assert post(client,f'/api/v1/mentoring/submissions/{first_id}/review/',{'accepted':False}).status_code==400
    assert post(client,f'/api/v1/mentoring/submissions/{first_id}/review/',{'accepted':False,'comment':'Переделать'}).status_code==201
    client.force_login(d['mentee'])
    second=post(client,f'/api/v1/mentoring/tasks/{task_id}/submit/',{'result_text':'Готово'})
    assert second.status_code==201
    client.force_login(d['mentor'])
    assert post(client,f"/api/v1/mentoring/submissions/{second.json()['id']}/review/",{'accepted':True}).status_code==201
    assert MentoringTask.objects.get(pk=task_id).status=='completed'
    assert TaskReview.objects.count()==2
    assert client.get(f'/api/v1/mentoring/pairs/{pair_id}/summary/').json()['task_progress']==100
    goal.refresh_from_db();assert goal.status=='planned';assert goal.evaluations.count()==0
    activity.refresh_from_db();assert activity.status!='completed'

@pytest.mark.django_db
def test_task_cancellation_and_input_validation(client,domain):
    d=domain
    client.force_login(d['hr'])
    pair_id=post(client,'/api/v1/mentoring/pairs/assign/',{'program_id':d['prog'].pk,'mentor_id':d['m'].pk,'mentee_id':d['t'].pk}).json()['id']
    client.force_login(d['mentor'])
    task=post(client,f'/api/v1/mentoring/pairs/{pair_id}/tasks/',{'title':'Отменить','description':'Описание'})
    assert task.status_code==201
    task_id=task.json()['id']
    url=f'/api/v1/mentoring/tasks/{task_id}/cancel/'
    assert post(client,url,{'reason':None}).status_code==400
    assert post(client,url,{'reason':'Сменились приоритеты'}).status_code==200
    assert post(client,url,{'reason':'Повторно'}).status_code==409
    assert MentoringTask.objects.get(pk=task_id).status=='cancelled'
    client.force_login(d['mentee'])
    assert post(client,f'/api/v1/mentoring/tasks/{task_id}/submit/',{'result_text':None}).status_code==400
    assert client.get(f'/api/v1/mentoring/programs/{d["prog"].pk}/summary/').status_code==200
    assert client.get(f'/api/v1/mentoring/programs/{d["prog"].pk}/events/').status_code==403
