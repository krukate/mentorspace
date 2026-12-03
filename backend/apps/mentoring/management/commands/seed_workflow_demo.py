"""Create the synthetic supporting accounts for the fork's live walkthrough."""

import os

from django.conf import settings
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.accounts.models import Employee, User
from apps.mentoring.models import MentorProfile


DEMO_MARKER = 'MENTORSPACE_WORKFLOW_DEMO'
ACTORS = (
    ('admin', 'Демо Администратор'),
    ('hr', 'Демо HR'),
    ('manager', 'Демо Руководитель'),
    ('mentor', 'Демо Наставник'),
)


class Command(BaseCommand):
    help = 'Create the four supporting accounts for the local MentorSpace demonstration.'

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG or not settings.SETTINGS_MODULE.endswith('.dev'):
            raise CommandError('Демо доступно только в settings.dev с DEBUG=True.')
        password = os.environ.get('DEMO_PASSWORD')
        if not password:
            raise CommandError('Укажите DEMO_PASSWORD.')
        try:
            validate_password(password)
        except ValidationError as error:
            raise CommandError(' '.join(error.messages)) from error

        for role, name in ACTORS:
            email = f'{role}@workflow.demo.local'
            user = User.objects.filter(email__iexact=email).first()
            if user is None:
                user = User.objects.create_user(email, password, first_name=DEMO_MARKER)
                user.groups.add(Group.objects.get(name=role))
                employee = Employee.objects.create(user=user, full_name=name)
            else:
                if user.first_name != DEMO_MARKER:
                    raise CommandError(f'Адрес {email} занят существующей учётной записью.')
                employee = getattr(user, 'employee', None)
                if not employee or not user.is_active or not user.groups.filter(name=role).exists():
                    raise CommandError(f'Проверьте карточку и роль демо-пользователя {email}.')

            if role == 'mentor':
                profile, _ = MentorProfile.objects.get_or_create(
                    employee=employee, defaults={'is_available': True, 'capacity': 3},
                )
                if not profile.is_available or profile.capacity <= employee.mentor_pairs.filter(status='active').count():
                    raise CommandError('У демо-наставника нет свободных мест. Проверьте его настройки.')
        self.stdout.write(self.style.SUCCESS('Демо-аккаунты администратора, HR, руководителя и наставника готовы.'))
