"""Stage 07 regression and access tests (PostgreSQL required)."""
import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.utils import timezone
from apps.accounts.models import Employee
from apps.mentoring.models import MentoringProgram, MentoringPair, ProgramParticipant
from apps.surveys.models import SurveyTemplate, SurveyQuestion, SurveyResponse, SurveyAnswer, SurveyAssignment

BASE='/api/v1/surveys/'
def person(email, role):
    u=get_user_model().objects.create_user(email=email,password='test-pass-123456')
    u.groups.add(Group.objects.get_or_create(name=role)[0])
    return u,Employee.objects.create(user=u,full_name=email)

@pytest.fixture
def setup(db):
    u,e=person('stage07-worker@example.test','employee')
    other,o=person('stage07-other@example.test','employee')
    mgr,m=person('stage07-manager@example.test','manager')
    e.manager=m;e.save()
    mentor,me=person('stage07-mentor@example.test','mentor')
    t=SurveyTemplate.objects.create(title='Диагностика',target_role='all',purpose='Тест',is_active=True)
    questions=[SurveyQuestion.objects.create(template=t,position=1,question_text='Уровень',answer_type='scale',scale_min=1,scale_max=5), SurveyQuestion.objects.create(template=t,position=2,question_text='Опыт',answer_type='numeric'), SurveyQuestion.objects.create(template=t,position=3,question_text='Комментарий',answer_type='text')]
    p=MentoringProgram.objects.create(title='Программа',program_type='adaptation',start_date=timezone.localdate(),status='active')
    pair=MentoringPair.objects.create(program=p,mentor=me,mentee=e,assigned_by=m)
    ProgramParticipant.objects.create(program=p,employee=e,role='mentee')
    return locals()

def payload(d,phase='baseline',value=2,num=10,comment='До',**kw):
    q=d['questions']
    return {'template':d['t'].pk,'phase':phase,'answers':[{'question':q[0].pk,'numeric_answer':value},{'question':q[1].pk,'numeric_answer':num},{'question':q[2].pk,'text_answer':comment}],**kw}

def post(client,p):
    # Create a distinct assignment per measurement, as the production API requires.
    user=Employee.objects.get(user__email='stage07-worker@example.test')
    issuer=Employee.objects.get(user__email='stage07-manager@example.test')
    a=SurveyAssignment.objects.create(template_id=p['template'],assigned_by=issuer,respondent=user,
        program_id=p.get('program'),pair_id=p.get('pair'),phase=p['phase'])
    return client.post(BASE+'responses/',{**p,'assignment':a.pk},content_type='application/json')
def compare(client,d,**params):
    from urllib.parse import urlencode
    return client.get(BASE+'comparison/?'+urlencode({'employee_id':d['e'].pk,'template_id':d['t'].pk,**params}))

@pytest.mark.django_db
def test_baseline_followup_delta_and_text(setup,client):
    d=setup;client.force_login(d['u'])
    assert post(client,payload(d,phase='followup')).status_code==400
    a=post(client,payload(d));assert a.status_code==201
    b=post(client,payload(d,phase='followup',value=4,num=8,comment='После'));assert b.status_code==201,b.content
    assert SurveyResponse.objects.count()==2 and SurveyAnswer.objects.count()==6
    result=compare(client,d);assert result.status_code==200,result.content
    info=result.json();assert info['status']=='ready' and info['numeric_count']==2
    assert [r['delta'] for r in info['numeric']]==['2.00','-2.00']
    assert info['numeric'][0]['direction']=='increase' and info['numeric'][1]['direction']=='decrease'
    assert info['average_delta'] is None
    assert info['text'][0]['baseline']=='До' and info['text'][0]['followup']=='После'
    assert a.json()['answers'][0]['numeric_answer']=='2.00'

@pytest.mark.django_db
def test_missing_result_multiple_measurements_and_zero_delta(setup,client):
    d=setup;client.force_login(d['u'])
    assert compare(client,d).json()['status']=='missing_baseline'
    first=post(client,payload(d,value=1));assert first.status_code==201
    assert compare(client,d).json()['status']=='missing_followup'
    post(client,payload(d,value=5))
    follow=post(client,payload(d,phase='followup',value=3))
    latest=post(client,payload(d,phase='followup',value=1))
    result=compare(client,d).json()
    assert result['baseline_id']==first.json()['id'] and result['followup_id']==latest.json()['id']
    assert result['numeric'][0]['direction']=='unchanged' and result['numeric'][0]['delta']=='0.00'
    chosen=compare(client,d,followup_id=follow.json()['id']).json()
    assert chosen['numeric'][0]['delta']=='2.00'

@pytest.mark.django_db
def test_exact_pair_program_and_methodology(setup,client):
    d=setup;client.force_login(d['u'])
    pair=d['pair'].pk;program=d['p'].pk
    assert post(client,payload(d,program=program,pair=pair)).status_code==201
    assert post(client,payload(d,phase='followup')).status_code==400
    assert post(client,payload(d,phase='followup',program=program)).status_code==400
    assert post(client,payload(d,phase='followup',program=program,pair=pair)).status_code==201
    assert compare(client,d).json()['status']=='missing_baseline'
    assert compare(client,d,program_id=program).json()['status']=='missing_baseline'
    assert compare(client,d,program_id=program,pair_id=pair).json()['status']=='ready'
    assert compare(client,d,program_id=99999,pair_id=pair).status_code==400
    t2=SurveyTemplate.objects.create(title='Иная методика',target_role='all',purpose='Другое',is_active=True)
    SurveyQuestion.objects.create(template=t2,position=1,question_text='Вопрос',answer_type='text')
    assert compare(client,d,template_id=t2.pk,program_id=program,pair_id=pair).json()['status']=='missing_baseline'
    client.force_login(d['other'])
    assert compare(client,d,program_id=program,pair_id=pair).status_code==403
    assert post(client,payload(d,phase='followup',program=program,pair=pair)).status_code in (403,404)

@pytest.mark.django_db
def test_permissions_atomic_validation_and_immutable_questions(setup,client):
    d=setup;client.force_login(d['u'])
    baseline=post(client,payload(d));assert baseline.status_code==201
    malformed=payload(d,phase='followup');malformed['answers'][0]['numeric_answer']=99
    assert post(client,malformed).status_code==400
    assert SurveyResponse.objects.count()==1
    client.force_login(d['other'])
    assert compare(client,d).status_code==403
    client.force_login(d['mgr'])
    assert compare(client,d).status_code==403
    hr,_=person('stage07-hr@example.test','hr');client.force_login(hr)
    assert client.patch(BASE+f'templates/{d["t"].pk}/questions/{d["questions"][0].pk}/',{'scale_max':10},content_type='application/json').status_code==400
    assert client.get(BASE+'comparison/?employee_id=not-a-number&template_id=1').status_code==400
    client.force_login(d['u'])
    assert client.get(BASE+f'responses/{baseline.json()["id"]}/').status_code==200
