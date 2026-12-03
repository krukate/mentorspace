"""Stage 07.1 contract: only assigned submissions, explicit read grants, immutable past answers."""
import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.utils import timezone
from apps.accounts.models import Employee
from apps.mentoring.models import MentoringProgram, MentoringPair, ProgramParticipant
from apps.surveys.models import SurveyTemplate, SurveyQuestion, SurveyResponse, SurveyAssignment

BASE='/api/v1/surveys/'
def person(email,role):
    user=get_user_model().objects.create_user(email=email,password='Example-password-123')
    user.groups.add(Group.objects.get_or_create(name=role)[0])
    return user,Employee.objects.create(user=user,full_name=email)
def post(client,url,data=None):return client.post(BASE+url,data or {},content_type='application/json')

@pytest.fixture
def scenario(db):
    hr,h=person('s71-hr@example.test','hr')
    mentor,m=person('s71-mentor@example.test','mentor')
    pupil,e=person('s71-pupil@example.test','employee')
    stranger,x=person('s71-other@example.test','mentor')
    program=MentoringProgram.objects.create(title='Адаптация',program_type='adaptation',start_date=timezone.localdate(),status='active')
    pair=MentoringPair.objects.create(program=program,mentor=m,mentee=e,assigned_by=h)
    template=SurveyTemplate.objects.create(title='Диагностика',purpose='Оценка навыков',target_role='all',is_active=True,created_by=h)
    question=SurveyQuestion.objects.create(template=template,position=1,question_text='Навык',answer_type='scale',scale_min=1,scale_max=5)
    return locals()

def assign(client,d,phase='baseline'):
    return post(client,'assignments/',{'template':d['template'].pk,'respondent':d['e'].pk,'phase':phase,'program':d['program'].pk,'pair':d['pair'].pk})
def answer(client,d,assignment,value=3):
    return post(client,'responses/',{'assignment':assignment,'template':d['template'].pk,'phase':'baseline','program':d['program'].pk,'pair':d['pair'].pk,'answers':[{'question':d['question'].pk,'numeric_answer':value}]})

@pytest.mark.django_db
def test_submission_requires_assignment_and_disappears_from_inbox(scenario,client):
    d=scenario;client.force_login(d['pupil'])
    assert answer(client,d,999).status_code==404
    assert post(client,'assignments/',{'template':d['template'].pk,'respondent':d['e'].pk,'phase':'baseline'}).status_code==403
    client.force_login(d['hr'])
    created=assign(client,d);assert created.status_code==201,created.content
    aid=created.json()['id']
    client.force_login(d['pupil'])
    assert client.get(BASE+'assignments/').json()['count']==1
    result=answer(client,d,aid);assert result.status_code==201,result.content
    assert SurveyAssignment.objects.get(pk=aid).status=='completed'
    assert answer(client,d,aid).status_code==400
    assert client.get(BASE+'assignments/').json()['results'][0]['status']=='completed'
    assert SurveyResponse.objects.count()==1

@pytest.mark.django_db
def test_mentor_cannot_assign_to_another_mentors_pair(scenario,client):
    d=scenario;client.force_login(d['mentor'])
    assert assign(client,d).status_code==201
    assert assign(client,d).status_code==400
    client.force_login(d['stranger'])
    for employee, role in ((d['x'], 'mentor'), (d['e'], 'mentee')):
        ProgramParticipant.objects.create(program=d['program'], employee=employee, role=role)
    assert assign(client,d).status_code==403
    assert post(client, 'assignments/', {'template': d['template'].pk, 'respondent': d['e'].pk,
        'program': d['program'].pk, 'phase': 'baseline'}).status_code == 403
    assert post(client,'templates/',{'title':'Моя','purpose':'X','target_role':'all','is_active':True}).status_code==201


def test_mentor_cannot_assign_without_an_active_pair(scenario, client):
    d = scenario
    d["pair"].status = "completed"
    d["pair"].save(update_fields=["status"])
    client.force_login(d["mentor"])
    payload = {"template": d["template"].pk, "respondent": d["e"].pk, "phase": "baseline"}
    response = post(client, "assignments/", payload)
    assert response.status_code == 403, response.content
    assert post(client, "assignments/", {**payload, "respondent": d["x"].pk}).status_code == 403

    _, mentee = person("before-pair@example.test", "employee")
    for employee, role in ((d["m"], "mentor"), (mentee, "mentee")):
        ProgramParticipant.objects.create(program=d["program"], employee=employee, role=role)
    search = "/api/v1/employees/search/?scope=survey_assignments"
    assert {row["id"] for row in client.get(search).json()} == set()
    response = post(client, "assignments/", {**payload, "respondent": mentee.pk, "program": d["program"].pk})
    assert response.status_code == 403, response.content

    client.force_login(d["hr"])
    response = post(client, "assignments/", {**payload, "respondent": d["x"].pk})
    assert response.status_code == 201, response.content


@pytest.mark.django_db
def test_explicit_access_grant_and_immediate_revoke(scenario,client):
    admin, _ = person('survey-admin@example.test', 'admin')
    d=scenario;client.force_login(d['hr']);aid=assign(client,d).json()['id']
    client.force_login(d['pupil']);result=answer(client,d,aid);assert result.status_code==201
    rid=result.json()['id']
    client.force_login(d['mentor'])
    assert client.get(BASE+f'responses/{rid}/').status_code==404
    assert client.get(BASE+'responses/').json()['count']==0
    client.force_login(d['pupil'])
    payload = {'grantee':d['m'].pk,'respondent':d['e'].pk,'program':d['program'].pk,'pair':d['pair'].pk,'can_view_answers':True}
    assert post(client, 'access-grants/', payload).status_code == 403
    assert client.get(BASE+'access-grants/').status_code == 403
    client.force_login(admin)
    grant=post(client,'access-grants/',payload)
    assert grant.status_code==201,grant.content
    gid=grant.json()['id']
    client.force_login(d['mentor'])
    assert client.get(BASE+f'responses/{rid}/').status_code==200
    client.force_login(d['pupil'])
    assert post(client,f'access-grants/{gid}/revoke/').status_code==403
    client.force_login(admin)
    assert post(client,f'access-grants/{gid}/revoke/').status_code==200
    client.force_login(d['mentor'])
    assert client.get(BASE+f'responses/{rid}/').status_code==404

@pytest.mark.django_db
def test_hr_receives_results_by_default(scenario,client):
    d=scenario;client.force_login(d['hr']);aid=assign(client,d).json()['id']
    client.force_login(d['pupil']);rid=answer(client,d,aid).json()['id']
    client.force_login(d['hr']);assert client.get(BASE+f'responses/{rid}/').status_code==200
    assert client.get(BASE+'responses/').json()['count']==1

@pytest.mark.django_db
def test_repeated_assignment_requires_new_request(scenario,client):
    d=scenario;client.force_login(d['hr']);aid=assign(client,d).json()['id']
    client.force_login(d['pupil']);assert answer(client,d,aid).status_code==201
    client.force_login(d['hr']);fresh=assign(client,d);assert fresh.status_code==201
    assert fresh.json()['id']!=aid
    assert SurveyResponse.objects.count()==1
