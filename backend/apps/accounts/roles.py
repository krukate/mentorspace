from django.contrib.auth.models import Group, Permission
from django.db import DEFAULT_DB_ALIAS

ROLE_NAMES = ("employee", "mentor", "manager", "hr", "admin")
ROLE_PERMISSIONS = {
    "employee": ("view_employee",),
    "mentor": ("view_employee",),
    "manager": ("view_employee",),
    "hr": ("view_employee", "add_employee", "change_employee"),
    "admin": ("view_employee", "add_employee", "change_employee", "view_user", "add_user", "change_user", "view_group", "add_group", "change_group"),
}


def sync_groups(using=DEFAULT_DB_ALIAS):
    """Idempotent creation; do not remove previously assigned user memberships."""
    for role in ROLE_NAMES:
        group, _ = Group.objects.using(using).get_or_create(name=role)
        expected = Permission.objects.using(using).filter(
            codename__in=ROLE_PERMISSIONS[role],
            content_type__app_label__in=("accounts", "auth"),
        )
        # Assign this project's narrowly scoped permissions, not global model access.
        group.permissions.add(*expected)
