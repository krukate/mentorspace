from django.core.management.base import BaseCommand
from apps.accounts.roles import sync_groups


class Command(BaseCommand):
    help = "Create/update five predefined Django Groups and scoped permissions"

    def handle(self, *args, **options):
        sync_groups()
        self.stdout.write(self.style.SUCCESS("Roles synchronized"))
