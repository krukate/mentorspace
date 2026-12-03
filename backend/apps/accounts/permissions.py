from rest_framework.permissions import BasePermission


def has_role(user, *roles):
    return bool(user and user.is_authenticated and user.is_active and user.groups.filter(name__in=roles).exists())


class HasAnyRole(BasePermission):
    """Declare allowed_roles on views. Never substitute for queryset/object checks."""
    def has_permission(self, request, view):
        return has_role(request.user, *view.allowed_roles)


class IsSelfOrAuthorizedStaff(BasePermission):
    """Employee objects: owner, direct manager, HR or admin only."""
    def has_object_permission(self, request, view, obj):
        actor = request.user
        if not actor.is_authenticated or not actor.is_active:
            return False
        if obj.user_id == actor.pk:
            return True
        if has_role(actor, "hr", "admin"):
            return True
        return has_role(actor, "manager") and obj.manager_id is not None and obj.manager.user_id == actor.pk
