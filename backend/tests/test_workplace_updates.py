from django.contrib.auth.models import Group
from django.utils import timezone

from apps.accounts.models import User
from apps.communications.models import Notification
from apps.idp.models import DevelopmentPlan
from apps.mentoring.models import MentoringPair
from apps.surveys.models import SurveyAccessGrant
from tests.test_stage05_mentoring import domain, person, post
from tests.test_stage071_assignments import scenario, answer


def test_dashboard_direct_messages_and_deletion(client, domain):
    manager, boss = person('supervisor@example.test', 'manager')
    for subordinate in ('t', 'm', 'h'):
        domain[subordinate].manager = boss
        domain[subordinate].save()
    pair = MentoringPair.objects.create(program=domain['prog'], mentor=domain['m'], mentee=domain['t'], assigned_by=domain['h'])
    client.force_login(domain['mentor'])
    path = f'/api/v1/chats/direct/{boss.pk}/'
    message = post(client, path, {'text':'Вопрос руководителю'})
    assert message.status_code == 201
    task_id = post(client, f'/api/v1/mentoring/pairs/{pair.pk}/tasks/', {'title':'Задание','description':'Описание'}).json()['id']
    task_path = f'/api/v1/mentoring/tasks/{task_id}/'
    client.force_login(domain['mentee'])
    assert client.delete(task_path).status_code == 403
    assert client.get('/api/v1/dashboard/').json()['personal']['tasks'] == 1
    client.force_login(manager)
    dash = client.get('/api/v1/dashboard/').json()
    assert dash['load'][0]['count'] == 1
    assert dash['team'][0]['tasks'] == 1
    chats = client.get('/api/v1/chats/').json()
    assert {c['peer_id'] for c in chats} == {domain[k].pk for k in ('m','t','h')}
    thread = f"/api/v1/chats/direct/{domain['m'].pk}/"
    assert client.get(thread).json()['results'][0]['text'] == 'Вопрос руководителю'
    assert post(client, thread+'read/', {'ids':[message.json()['id']]}).json()['updated'] == 1
    assert client.delete(task_path).status_code == 204
    assert client.get(task_path).status_code == 404
    client.force_login(domain['stranger'])
    assert client.get(thread).status_code == 403


def test_routed_answers_and_notices(client, scenario):
    d = scenario
    payload = {'template':d['template'].pk, 'program':d['program'].pk, 'pair':d['pair'].pk,
               'respondent':d['e'].pk, 'phase':'baseline'}
    path = '/api/v1/surveys/'
    client.force_login(d['hr'])
    assignment = post(client, path+'assignments/', {**payload,'result_recipients':[d['x'].pk]}).json()['id']
    client.force_login(d['pupil'])
    result = answer(client,d,assignment).json()['id']
    notice = Notification.objects.filter(kind='survey_completed',source_id=result)
    assert set(notice.values_list('recipient_id',flat=True)) == {d['x'].pk,d['h'].pk}
    client.force_login(d['stranger'])
    assert client.get(f'{path}responses/{result}/').status_code == 200
    client.force_login(d['mentor'])
    assignment = post(client, path+'assignments/',payload).json()['id']
    client.force_login(d['pupil'])
    assert answer(client,d,assignment).json() == {'submitted':True}
    notice = Notification.objects.get(kind='survey_completed',recipient=d['m'])
    SurveyAccessGrant.objects.create(grantee=d['h'], respondent=d['e'], granted_by=d['x'])
    for user, expected in ((d['pupil'],404),(d['hr'],404),(d['mentor'],200)):
        client.force_login(user)
        assert client.get(f'{path}responses/{notice.source_id}/').status_code == expected


def test_admin_without_profile_and_inline_competency(client, domain):
    admin = User.objects.create_user(email='admin-no-profile@example.test')
    admin.groups.add(Group.objects.get_or_create(name='admin')[0])
    client.force_login(domain['hr'])
    assert post(client,'/api/v1/administration/employee-requests/',{'email':'new@example.test','full_name':'Новичок'}).status_code == 201
    client.force_login(admin)
    assert client.get('/api/v1/notifications/unread/').json()['count'] == 1
    assert post(client,'/api/v1/notifications/read-all/').json()['updated'] == 1
    today = timezone.localdate()
    plan = DevelopmentPlan.objects.create(employee=domain['t'],period_start=today,period_end=today)
    payload = {'code':'NEW','name':'Переговоры','type':'Коммуникация'}
    client.force_login(domain['stranger'])
    assert post(client,f'/api/v1/plans/{plan.pk}/competencies/',payload).status_code == 404
    client.force_login(domain['mentee'])
    skill = post(client,f'/api/v1/plans/{plan.pk}/competencies/',payload)
    assert skill.status_code == 201
    assert skill.json()['id'] in [c['id'] for c in client.get('/api/v1/competencies/').json()['results']]
