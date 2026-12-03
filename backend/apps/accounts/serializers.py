from rest_framework import serializers
from .models import Employee
from .roles import ROLE_NAMES


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, trim_whitespace=False)


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True, trim_whitespace=False, required=False)
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)


class EmployeeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Employee
        fields = ("id", "full_name", "department", "position", "manager")
        read_only_fields = fields


def current_user_payload(user):
    try:
        employee_id = user.employee.pk
    except Employee.DoesNotExist:
        employee_id = None
    roles = list(user.groups.filter(name__in=ROLE_NAMES).order_by("name").values_list("name", flat=True))
    return {"id": user.pk, "email": user.email, "employee_id": employee_id, "roles": roles,
            "must_change_password": user.must_change_password, "available_actions": ["view_profile", "change_password"]}
