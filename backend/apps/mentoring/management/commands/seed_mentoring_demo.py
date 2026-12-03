"""Extension of the stage 04 demo; no production execution or password literals."""
import os
from datetime import timedelta
from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.models import Group
from django.db import transaction
from django.utils import timezone
from apps.accounts.models import Employee
from apps.idp.models import DevelopmentGoal
from apps.idp import services as idp_services
from apps.mentoring.models import (MentoringProgram, ProgramStage, MentorProfile, MentorCompetency,
                                  ProgramParticipant, MentoringPair, MentoringSession, MentoringTask)
from apps.mentoring.services import assign_pair
from apps.idp.management.commands.seed_idp_demo import DEMO_MARKER


class Command(BaseCommand):
    help = 'Dev only: creates repeatable mentoring demo based on stage 04 accounts'

    @transaction.atomic
    def handle(self, *args, **kwargs):
        if not settings.DEBUG or not settings.SETTINGS_MODULE.endswith('.dev'):
            raise CommandError('Демо запрещено вне settings.dev и DEBUG=True')
        if not os.environ.get('DEMO_PASSWORD'):
            raise CommandError('Укажите DEMO_PASSWORD')
        # The existing command checks both identities are marked as demo and never rotates their passwords.
        call_command('seed_idp_demo', verbosity=0)
        hr = Employee.objects.select_related('user').get(user__email='hr@demo.local')
        employee = Employee.objects.get(user__email='employee@demo.local')
        if hr.user.first_name != DEMO_MARKER:
            raise CommandError('HR не принадлежит демонстрационному набору')
        hr.user.groups.add(Group.objects.get_or_create(name='mentor')[0])
        profile, _ = MentorProfile.objects.get_or_create(employee=hr, defaults={
            'specialization':'Адаптация и Python', 'experience':'Опыт руководства учебными проектами',
            'capacity':2,'is_available':True,
        })
        if profile.capacity < 1 or not profile.is_available:
            raise CommandError('Демо-наставник недоступен; существующий профиль не изменён')
        goal = DevelopmentGoal.objects.filter(plan__employee=employee,competency__code='DEMO04_PY').first()
        if goal and goal.plan.status=='draft':
            idp_services.submit(goal.plan_id, employee.user)
            idp_services.decide(goal.plan_id, hr.user, True, 'Демонстрационное согласование')
        if goal and goal.competency_id:
            MentorCompetency.objects.get_or_create(mentor_profile=profile,competency_id=goal.competency_id,defaults={'proficiency_level':4})
        today=timezone.localdate()
        title='Демо: адаптация и развитие Python'
        marker='STAGE05_SEED_PROGRAM'
        existing=MentoringProgram.objects.filter(title=title).first()
        if existing and marker not in existing.description:
            raise CommandError('Программа с демонстрационным названием существует, но не принадлежит seed')
        program,_=MentoringProgram.objects.get_or_create(title=title, defaults={
            'program_type':'adaptation','description':'STAGE05_SEED_PROGRAM: практическая демонстрация этапа 05',
            'objectives':'Развитие компетенций через встречи и проверяемые задания',
            'start_date':today,'end_date':today+timedelta(days=90),'status':'active','responsible':hr,
        })
        for n, title in enumerate(('Знакомство и диагностика','Работа над заданиями','Подведение итогов'),1):
            ProgramStage.objects.get_or_create(program=program,stage_order=n,defaults={'title':title})
        for member, role in ((hr,'mentor'),(employee,'mentee')):
            ProgramParticipant.objects.get_or_create(program=program,employee=member,role=role,defaults={'status':'active'})
        pair=MentoringPair.objects.filter(program=program,mentee=employee,status='active').first()
        if not pair:
            pair=assign_pair(program,hr,employee,hr.user)
        MentoringSession.objects.get_or_create(pair=pair,topic='Первая встреча',defaults={
            'planned_at':timezone.now()+timedelta(days=3),'agenda':'Знакомство и обсуждение целей ИПР','format':'online',
        })
        MentoringTask.objects.get_or_create(pair=pair,title='Практика Python',defaults={
            'description':'Подготовить небольшой Python-скрипт и описать результат',
            'acceptance_criteria':'Код запускается и снабжён описанием',
            'due_at':timezone.now()+timedelta(days=14),'goal':goal,
        })
        self.stdout.write(self.style.SUCCESS('Демо-наставничество создано/проверено без изменения чужих учётных записей'))
