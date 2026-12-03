from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.accounts.models import LoginAttempt


class Command(BaseCommand):
    help = "Удалить истёкшие счётчики входа старше заданного числа дней."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=30)

    def handle(self, *args, **options):
        days = options["days"]
        if days < 1:
            raise CommandError("Срок хранения должен быть не меньше суток.")
        count, _ = LoginAttempt.objects.filter(window_started__lt=timezone.now() - timedelta(days=days)).delete()
        self.stdout.write(str(count))
