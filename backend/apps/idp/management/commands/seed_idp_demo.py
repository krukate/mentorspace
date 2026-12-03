"""Local-only, repeatable demo data; never modify an existing non-demo identity."""
import os
from datetime import timedelta
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from apps.accounts.models import Employee
from apps.competencies.models import Competency
from apps.idp.models import DevelopmentPlan, DevelopmentGoal, DevelopmentActivity

DEMO_MARKER = 'IDP_DEMO_04'

class Command(BaseCommand):
    help = 'Создать локальные демонстрационные HR и сотрудника с ИПР'

    @transaction.atomic
    def handle(self, *args, **kwargs):
        if not settings.DEBUG or not settings.SETTINGS_MODULE.endswith('.dev'):
            raise CommandError('Команда доступна только в settings.dev с DEBUG=True')
        password = os.environ.get('DEMO_PASSWORD')
        if not password or len(password) < 8:
            raise CommandError('Укажите DEMO_PASSWORD (от 8 символов) через переменную окружения')
        User = get_user_model()
        identities = ('hr@demo.local', 'employee@demo.local')
        for email in identities:
            existing = User.objects.filter(email=email).first()
            if existing and existing.first_name != DEMO_MARKER:
                raise CommandError(f'Учётная запись {email} уже существует и не принадлежит seed_idp_demo')
        hr_role, _ = Group.objects.get_or_create(name='hr')
        manager_role, _ = Group.objects.get_or_create(name='manager')
        employee_role, _ = Group.objects.get_or_create(name='employee')
        users = {}
        for email, full_name, roles in (
            ('hr@demo.local', 'Демо — HR и руководитель', [hr_role, manager_role]),
            ('employee@demo.local', 'Демо — сотрудник', [employee_role]),
        ):
            user, created = User.objects.get_or_create(email=email, defaults={'first_name': DEMO_MARKER})
            if created:
                user.set_password(password)
                user.save(update_fields=['password'])
                user.groups.add(*roles)
            profile, _ = Employee.objects.get_or_create(user=user, defaults={'full_name': full_name})
            users[email] = profile
        worker = users['employee@demo.local']
        hr = users['hr@demo.local']
        if worker.manager_id is None:
            worker.manager = hr
            worker.save(update_fields=['manager'])
        competencies = []
        for code, name in [('DEMO04_COMM','Коммуникация с командой'), ('DEMO04_PY','Python'), ('DEMO04_SQL','Работа с SQL')]:
            competence, _ = Competency.objects.get_or_create(code=code, defaults={'name': name, 'type': 'professional', 'description': 'Демонстрационная компетенция'})
            competencies.append(competence)
        today = timezone.localdate()
        plan = DevelopmentPlan.objects.filter(employee=worker, goals__competency__code='DEMO04_COMM').first()
        if plan is None:
            plan = DevelopmentPlan.objects.create(employee=worker, period_start=today, period_end=today+timedelta(days=90), status='draft')
            for i, competence in enumerate(competencies):
                goal = DevelopmentGoal.objects.create(plan=plan, competency=competence, title=f'Развить навык: {competence.name}', success_criteria='Продемонстрировать практический результат и пройти оценку руководителя', target_level=3+i, deadline=today+timedelta(days=75), priority=1 if i==0 else 2)
                DevelopmentActivity.objects.create(goal=goal, title=f'Выполнить практическое задание по теме «{competence.name}»', activity_type='practice', due_at=today+timedelta(days=45+i*10), responsible=worker)
        self.stdout.write(self.style.SUCCESS('Демо-данные ИПР созданы/проверены. Пароль существующих аккаунтов не изменялся.'))
