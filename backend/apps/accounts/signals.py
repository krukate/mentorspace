from .roles import sync_groups


def ensure_roles(sender, using, **kwargs):
    sync_groups(using=using)
