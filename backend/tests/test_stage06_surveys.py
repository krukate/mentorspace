from django.db import transaction
"""Stage 06 acceptance tests; run against PostgreSQL (pytest -q backend/tests/test_stage06_surveys.py)."""
import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import IntegrityError
from django.utils import timezone
from apps.accounts.models import Employee
from apps.mentoring.models import MentoringProgram, MentoringPair, ProgramParticipant
from apps.surveys.models import SurveyTemplate, SurveyQuestion, SurveyResponse, SurveyAnswer, SurveyAssignment

BASE='/api/v1/surveys/'
def person(email, role):
    user=get_user_model().objects.create_user(email=email,password='strong-example-pass-123')
    user.groups.add(Group.objects.get_or_create(name=role)[0])
    return user, Employee.objects.create(user=user,full_name=email)
def post(client,path,data): return client.post(BASE+path,data,content_type='application/json')
def patch(client,path,data): return client.patch(BASE+path,data,content_type='application/json')

@pytest.fixture
def case(db):
    hr,h=person('stage06-hr@test.local','hr')
    worker,w=person('stage06-worker@test.local','employee')
    other,o=person('stage06-other@test.local','employee')
    mentor,m=person('stage06-mentor@test.local','mentor')
    template=SurveyTemplate.objects.create(title='Самооценка',target_role='all',purpose='Первичная диагностика',is_active=True)
    q1=SurveyQuestion.objects.create(template=template,position=1,question_text='Оцените свой опыт',answer_type='scale',scale_min=1,scale_max=5)
    q2=SurveyQuestion.objects.create(template=template,position=2,question_text='Количество месяцев',answer_type='numeric')
    q3=SurveyQuestion.objects.create(template=template,position=3,question_text='Что хотите изучить?',answer_type='text')
    program=MentoringProgram.objects.create(title='Тест',program_type='adaptation',start_date=timezone.localdate(),status='active')
    pair=MentoringPair.objects.create(program=program,mentor=m,mentee=w,assigned_by=h)
    ProgramParticipant.objects.create(program=program,employee=w,role='mentee')
    return locals()

def payload(d, **kw):
    data={'template':d['template'].pk,'phase':'baseline','answers':[{'question':d['q1'].pk,'numeric_answer':3},{'question':d['q2'].pk,'numeric_answer':'12.50'},{'question':d['q3'].pk,'text_answer':'Хочу освоить Python'}]}
    data.update(kw)
    # Updated workflow: a questionnaire is submitted only against an assignment.
    pair_id = data.get('pair')
    if pair_id and data.get('program') is None:
        data['program'] = MentoringPair.objects.get(pk=pair_id).program_id
    a = SurveyAssignment.objects.create(template=d['template'],assigned_by=d['h'],respondent=d['w'],
        program_id=data.get('program'),pair_id=pair_id,phase=data['phase'])
    data['assignment'] = a.pk
    return data

@pytest.mark.django_db
def test_role_templates_question_types_and_edit(case,client):
    d=case;client.force_login(d['worker'])
    assert post(client,'templates/',{'title':'Нельзя','target_role':'all','purpose':'Test'}).status_code==403
    assert post(client,f'templates/{d["template"].pk}/questions/',{'position':4,'question_text':'Нельзя','answer_type':'text'}).status_code==403
    client.force_login(d['hr'])
    response=post(client,'templates/',{'title':'Новая анкета','target_role':'mentor','purpose':'Зачем','is_active':False})
    assert response.status_code==201
    tid=response.json()['id']
    for i,kind in enumerate(('scale','numeric','text'),1):
        obj={'position':i,'question_text':f'Вопрос {i}','answer_type':kind}
        if kind=='scale':obj.update(scale_min=1,scale_max=5)
        assert post(client,f'templates/{tid}/questions/',obj).status_code==201
    assert len(client.get(BASE+f'templates/{tid}/questions/').json())==3
    assert patch(client,f'templates/{tid}/',{'is_active':True}).status_code==200

@pytest.mark.django_db
def test_submission_and_immutable_used_methodology(case,client):
    d=case;client.force_login(d['worker'])
    r=post(client,'responses/',payload(d,pair=d['pair'].pk,program=d['program'].pk))
    assert r.status_code==201, r.content
    record=SurveyResponse.objects.get(pk=r.json()['id'])
    assert record.respondent==d['w'] and record.phase=='baseline' and record.answers.count()==3
    client.force_login(d['hr'])
    assert patch(client,f'templates/{d["template"].pk}/questions/{d["q1"].pk}/',{'question_text':'Другая формулировка'}).status_code==400
    assert post(client,f'templates/{d["template"].pk}/questions/',{'position':4,'question_text':'Четвёртый','answer_type':'text'}).status_code==400
    assert client.delete(BASE+f'templates/{d["template"].pk}/questions/{d["q1"].pk}/').status_code==400
    assert patch(client,f'templates/{d["template"].pk}/',{'title':'Иная методика'}).status_code==400
    assert patch(client,f'templates/{d["template"].pk}/',{'is_active':False}).status_code==200
    assert SurveyAnswer.objects.filter(response=record).count()==3

@pytest.mark.django_db
@pytest.mark.parametrize('change',[
    lambda d,p:p.update(answers=p['answers'][:-1]),
    lambda d,p:p['answers'][0].update(numeric_answer=6),
    lambda d,p:p['answers'][0].update(numeric_answer='2.50'),
    lambda d,p:p['answers'][1].update(numeric_answer='abc'),
    lambda d,p:p['answers'][2].update(text_answer='  '),
    lambda d,p:p['answers'][2].update(numeric_answer=5),
    lambda d,p:p['answers'][0].update(text_answer='неправильный тип'),
    lambda d,p:p['answers'].append(dict(p['answers'][0])),
    lambda d,p:p['answers'][0].update(question=9999999),
])
def test_validation_is_atomic(case,client,change):
    d=case;client.force_login(d['worker']);p=payload(d);change(d,p)
    assert post(client,'responses/',p).status_code==400
    assert SurveyResponse.objects.count()==0 and SurveyAnswer.objects.count()==0

@pytest.mark.django_db
def test_wrong_template_questions_and_spoofed_respondent(case,client):
    d=case;client.force_login(d['worker'])
    template2=SurveyTemplate.objects.create(title='Другая анкета',target_role='all',purpose='Другое',is_active=True)
    q=SurveyQuestion.objects.create(template=template2,position=1,question_text='Чужой вопрос',answer_type='text')
    p=payload(d);p['answers'][2]['question']=q.pk
    assert post(client,'responses/',p).status_code==400
    assert post(client,'responses/',payload(d,respondent=d['o'].pk)).status_code==400
    assert post(client,'responses/',payload(d,respondent_id=d['o'].pk)).status_code==400
    assert post(client,'responses/',payload(d,phase='followup')).status_code==400
    assert not SurveyResponse.objects.exists()

@pytest.mark.django_db
def test_pair_program_membership_and_object_scope(case,client):
    d=case;client.force_login(d['other'])
    assert post(client,'responses/',payload(d,pair=d['pair'].pk)).status_code in (403,404)
    assert post(client,'responses/',payload(d,program=d['program'].pk)).status_code in (403,404)
    assert client.get(BASE+'responses/').json()['count']==0
    client.force_login(d['worker'])
    program2=MentoringProgram.objects.create(title='Чужая',program_type='adaptation',start_date=timezone.localdate(),status='active')
    assert post(client,'responses/',payload(d,pair=d['pair'].pk,program=program2.pk)).status_code==400
    r=post(client,'responses/',payload(d,pair=d['pair'].pk))
    assert r.status_code==201
    assert r.json()['program']==d['program'].pk
    client.force_login(d['other'])
    assert client.get(BASE+f'responses/{r.json()["id"]}/').status_code==404
    client.force_login(d['hr'])
    assert client.get(BASE+f'responses/{r.json()["id"]}/').status_code==404

@pytest.mark.django_db
def test_db_unique_answer_and_existing_api(case,client):
    d=case;client.force_login(d['worker'])
    response=post(client,'responses/',payload(d))
    assert response.status_code==201
    entry=SurveyResponse.objects.get(pk=response.json()['id'])
    with transaction.atomic():
        with pytest.raises(IntegrityError):
            SurveyAnswer.objects.create(response=entry,question=d['q1'],numeric_answer=4)
    assert client.get('/api/v1/auth/me/').status_code==200
    assert client.get('/api/v1/mentoring/programs/').status_code==200
