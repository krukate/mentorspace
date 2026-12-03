import logging
import time

from django.core.management.base import BaseCommand, CommandError
from django.db import OperationalError, connection, transaction
from django.db.migrations.recorder import MigrationRecorder
from django.utils import timezone

from apps.mentoring.models import MentoringProgram
from apps.mentoring.services import activate_pair


@transaction.atomic
def publish(program_id):
    program = MentoringProgram.objects.select_for_update().get(pk=program_id)
    if program.status not in ("draft", "active") or not program.publish_pairs_at or program.publish_pairs_at > timezone.now():
        return
    pairs = list(program.pairs.filter(status="planned").select_related("program", "mentor", "mentee", "assigned_by__user").order_by("pk"))
    if not pairs:
        return
    for pair in pairs:
        activate_pair(pair)
    if program.status == "draft":
        program.status = "active"
        program.save(update_fields=["status"])


class Command(BaseCommand):
    help = "Публикует подготовленные пары и уведомления одной транзакцией на программу."

    def add_arguments(self, parser):
        parser.add_argument("--watch", action="store_true")

    def handle(self, *args, **options):
        watch = options["watch"]
        while True:
            try:
                applied = MigrationRecorder(connection).applied_migrations()
                if ("mentoring", "0004_mentoringprogram_publish_pairs_at") in applied:
                    self.publish_due(watch)
                elif not watch:
                    raise CommandError("Примените миграции перед публикацией.")
            except OperationalError:
                if not watch:
                    raise
                logging.exception("База данных временно недоступна.")
                connection.close()
            if not watch:
                return
            time.sleep(5)

    def publish_due(self, watch):
        due = MentoringProgram.objects.filter(publish_pairs_at__lte=timezone.now(), pairs__status="planned")
        for pk in due.values_list("pk", flat=True).distinct():
            try:
                publish(pk)
            except Exception:
                if not watch:
                    raise
                logging.exception("Не удалось опубликовать пары программы %s", pk)
