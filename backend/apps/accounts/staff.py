from base64 import b64encode
import secrets
import string

from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, connection, transaction
from django.db.models import Q
from django.db.models.functions import Collate
from django.shortcuts import get_object_or_404
from rest_framework import generics, serializers, status
from rest_framework.exceptions import MethodNotAllowed, PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import record_event
from apps.communications.models import Notification
from apps.communications.services import notify
from apps.mentoring.models import MentoringPair, MentoringProgram
from apps.organization.models import Department, Position

from .access_document import employee_access_document
from .models import Employee, EmployeeCreationRequest, User
from .permissions import HasAnyRole, has_role
from .roles import ROLE_NAMES


class StaffOnly:
    permission_classes = (HasAnyRole,)
    allowed_roles = ("hr", "admin")


class StaffEmployeeSerializer(serializers.ModelSerializer):
    user_id = serializers.IntegerField(read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)
    is_active = serializers.BooleanField(source="user.is_active", read_only=True)
    roles = serializers.SerializerMethodField()
    manager_name = serializers.CharField(source="manager.full_name", read_only=True, default=None)

    class Meta:
        model = Employee
        fields = ("id", "user_id", "full_name", "email", "is_active", "roles", "department", "position", "manager", "manager_name")

    def get_roles(self, employee):
        return sorted(group.name for group in employee.user.groups.all() if group.name in ROLE_NAMES)


class StaffEmployeeWrite(serializers.ModelSerializer):
    email = serializers.EmailField(max_length=254, required=False)

    class Meta:
        model = Employee
        fields = ("full_name", "email", "department", "position", "manager")

    def validate(self, values):
        unexpected = set(self.initial_data) - set(self.fields)
        if unexpected:
            raise serializers.ValidationError("Переданы поля, недоступные для записи.")
        if self.instance and "email" in values:
            raise serializers.ValidationError({"email": "Изменение адреса входа недоступно."})
        if not self.instance and "email" not in values:
            raise serializers.ValidationError({"email": "Укажите адрес входа."})
        return values


class EmployeeFilters(serializers.Serializer):
    search = serializers.CharField(max_length=100, required=False)
    department = serializers.IntegerField(min_value=1, max_value=2**63 - 1, required=False)
    position = serializers.IntegerField(min_value=1, max_value=2**63 - 1, required=False)
    active = serializers.BooleanField(required=False)


class StaffEmployeeCreate(StaffEmployeeWrite):
    roles = serializers.ListField(child=serializers.ChoiceField(ROLE_NAMES), min_length=1, max_length=len(ROLE_NAMES), required=False)
    temporary_password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128, required=False)

    class Meta(StaffEmployeeWrite.Meta):
        fields = (*StaffEmployeeWrite.Meta.fields, "roles", "temporary_password")


def employees():
    return Employee.objects.select_related("user", "manager").prefetch_related("user__groups")


def validate_profile(employee):
    try:
        employee.save()
    except DjangoValidationError as error:
        raise serializers.ValidationError(error.message_dict) from error


def lock_hierarchy():
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s, %s)", [14271, 1])


def ensure_account_control(actor, target):
    if target.pk == actor.pk:
        raise PermissionDenied("Собственной учётной записью нельзя управлять из этого раздела.")
    if target.is_superuser or target.is_staff or target.user_permissions.exists():
        raise PermissionDenied("Технической учётной записью управляет системный администратор.")
    target_roles = set(target.groups.values_list("name", flat=True))
    if target_roles - set(ROLE_NAMES):
        raise PermissionDenied("Недостаточно прав для управления этой учётной записью.")


def temporary_response(request, data, password, response_status=200):
    if request.query_params.get("credentials") == "docx":
        document = employee_access_document(data["full_name"], data["email"], password)
        credentials = {"access_document": b64encode(document).decode("ascii")}
    else:
        credentials = {"temporary_password": password}
    return Response(
        {**data, **credentials}, status=response_status,
        headers={"Cache-Control": "no-store"},
    )


class StaffEmployeeList(StaffOnly, generics.ListCreateAPIView):
    serializer_class = StaffEmployeeSerializer

    def get_queryset(self):
        query = EmployeeFilters(data=self.request.query_params.dict())
        query.is_valid(raise_exception=True)
        values = dict(query.validated_data)
        qs = employees().order_by("full_name", "pk")
        if search := values.pop("search", None):
            qs = qs.alias(search_name=Collate("full_name", "und-x-icu")).filter(Q(search_name__icontains=search) | Q(user__email__icontains=search))
        if "active" in values:
            values["user__is_active"] = values.pop("active")
        return qs.filter(**values)

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        if not has_role(request.user, "admin"):
            raise PermissionDenied("Создать сотрудника может только администратор.")
        serializer = StaffEmployeeCreate(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = dict(serializer.validated_data)
        lock_hierarchy()
        if EmployeeCreationRequest.objects.filter(email__iexact=values["email"], employee__isnull=True).exists():
            raise serializers.ValidationError({"email": "Завершите создание через поступивший запрос."})
        employee, password = create_employee(request.user, values)
        return temporary_response(request, StaffEmployeeSerializer(employee).data, password, status.HTTP_201_CREATED)


def generate_initial_password():
    groups = (string.ascii_uppercase, string.ascii_lowercase, string.digits, "!@#$%&*?")
    alphabet = "".join(groups)
    while True:
        password = "".join(secrets.choice(alphabet) for _ in range(8))
        if all(any(char in group for char in password) for group in groups):
            return password


def create_employee(actor, values):
    email = values.pop("email")
    roles = set(values.pop("roles", ["employee"]))
    groups = list(Group.objects.filter(name__in=roles))
    if len(groups) != len(roles):
        raise serializers.ValidationError({"roles": "Часть выбранных ролей недоступна."})
    password = values.pop("temporary_password", None)
    if password is None:
        password = generate_initial_password()
    else:
        try:
            validate_password(password, User(email=email))
        except DjangoValidationError as error:
            raise serializers.ValidationError({"temporary_password": error.messages}) from error
    try:
        with transaction.atomic():
            user = User.objects.create_user(email, password, must_change_password=True)
    except IntegrityError as error:
        if getattr(getattr(error.__cause__, "diag", None), "constraint_name", None) not in (
            "users_email_case_insensitive_unique", "users_email_key",
        ):
            raise
        raise serializers.ValidationError({"email": "Этот адрес уже используется."}) from error
    user.groups.add(*groups)
    employee = Employee(user=user, **values)
    validate_profile(employee)
    record_event(actor, "employee_created", "employee", employee.pk)
    return employee, password


class StaffEmployeeDetail(StaffOnly, generics.RetrieveAPIView):
    serializer_class = StaffEmployeeSerializer
    queryset = employees()

    def retrieve(self, request, *args, **kwargs):
        employee = self.get_object()
        pair_programs = MentoringPair.objects.filter(Q(mentor=employee) | Q(mentee=employee)).values("program_id")
        programs = MentoringProgram.objects.filter(
            Q(participants__employee=employee) | Q(pk__in=pair_programs),
        ).distinct().order_by("title", "pk").values("id", "title", "status")
        return Response({**self.get_serializer(employee).data, "programs": list(programs)})

    @transaction.atomic
    def patch(self, request, pk):
        lock_hierarchy()
        employee = get_object_or_404(Employee.objects.select_for_update(), pk=pk)
        values = request.data.copy()
        if "roles" in values and has_role(request.user, "admin"):
            roles = StaffEmployeeAccessInput(data={"roles": values["roles"]})
            roles.is_valid(raise_exception=True)
            del values["roles"]
            users = {u.pk: u for u in User.objects.select_for_update().filter(
                pk__in=(request.user.pk, employee.user_id)).order_by("pk")}
            actor, target = users[request.user.pk], users[employee.user_id]
            if not has_role(actor, "admin"):
                raise PermissionDenied()
            ensure_account_control(actor, target)
            update_employee_roles(actor, target, employee, roles.validated_data["roles"])
        serializer = StaffEmployeeWrite(employee, data=values, partial=True)
        serializer.is_valid(raise_exception=True)
        changed = False
        for field, value in serializer.validated_data.items():
            if getattr(employee, field) != value:
                setattr(employee, field, value)
                changed = True
        if changed:
            validate_profile(employee)
            record_event(request.user, "employee_updated", "employee", employee.pk)
        return Response(StaffEmployeeSerializer(employee).data)


class StaffEmployeeAccessInput(serializers.Serializer):
    is_active = serializers.BooleanField(required=False)
    reset_password = serializers.BooleanField(required=False)
    roles = serializers.ListField(child=serializers.ChoiceField(ROLE_NAMES), min_length=1, max_length=len(ROLE_NAMES), required=False)

    def validate(self, values):
        if set(self.initial_data) - set(self.fields) or not values:
            raise serializers.ValidationError("Укажите изменение доступа, ролей или сброс пароля.")
        return values


def update_employee_roles(actor, user, employee, roles):
    names = set(roles)
    if names != set(user.groups.values_list("name", flat=True)):
        groups = list(Group.objects.filter(name__in=names))
        if len(groups) != len(names):
            raise serializers.ValidationError({"roles": "Часть выбранных ролей недоступна."})
        user.groups.set(groups)
        record_event(actor, "employee_roles_changed", "employee", employee.pk)


class StaffEmployeeAccess(StaffOnly, APIView):
    allowed_roles = ("admin",)
    @transaction.atomic
    def post(self, request, pk):
        employee = get_object_or_404(Employee, pk=pk)
        users = {
            value.pk: value for value in User.objects.select_for_update().filter(
                pk__in=(request.user.pk, employee.user_id),
            ).order_by("pk")
        }
        actor, user = users[request.user.pk], users[employee.user_id]
        if not has_role(actor, "admin"):
            raise PermissionDenied()
        ensure_account_control(actor, user)
        serializer = StaffEmployeeAccessInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        password = None
        active = data.get("is_active", user.is_active)
        if data.get("reset_password") and not active:
            raise serializers.ValidationError({"reset_password": "Сначала восстановите доступ."})
        if "roles" in data:
            update_employee_roles(actor, user, employee, data["roles"])
        if active and (not user.is_active or data.get("reset_password")):
            password = generate_initial_password()
            user.set_password(password)
            user.must_change_password = True
            record_event(request.user, "employee_password_reset", "employee", employee.pk)
        if active != user.is_active:
            if not active:
                user.set_unusable_password()
                user.must_change_password = False
            user.is_active = active
            record_event(request.user, "employee_reactivated" if active else "employee_deactivated", "employee", employee.pk)
        user.save(update_fields=["is_active", "password", "must_change_password"])
        employee.user = user
        result = StaffEmployeeSerializer(employee).data
        return temporary_response(request, result, password) if password else Response(result)


class StaffDirectoryOptions(StaffOnly, APIView):
    def get(self, request):
        return Response({
            "departments": list(Department.objects.order_by("name", "pk").values("id", "name", "parent_id")),
            "positions": list(Position.objects.order_by("name", "pk").values("id", "name", "description")),
        })


class DepartmentWrite(serializers.ModelSerializer):
    class Meta:
        model = Department
        fields = ("id", "name", "parent")
        read_only_fields = ("id",)


class PositionWrite(serializers.ModelSerializer):
    class Meta:
        model = Position
        fields = ("id", "name", "description")
        read_only_fields = ("id",)


class DirectoryWriteView(StaffOnly, APIView):
    allowed_roles = ("admin",)
    serializer_class = None
    model = None
    entity_type = None

    @transaction.atomic
    def post(self, request, pk=None):
        if pk is not None:
            raise MethodNotAllowed("POST")
        lock_hierarchy()
        return self.save(request, None)

    @transaction.atomic
    def patch(self, request, pk=None):
        if pk is None:
            raise MethodNotAllowed("PATCH")
        lock_hierarchy()
        return self.save(request, get_object_or_404(self.model, pk=pk))

    def save(self, request, instance):
        serializer = self.serializer_class(instance, data=request.data, partial=instance is not None)
        serializer.is_valid(raise_exception=True)
        if instance is not None and not any(
            getattr(instance, field) != value for field, value in serializer.validated_data.items()
        ):
            return Response(serializer.data)
        try:
            obj = serializer.save()
        except DjangoValidationError as error:
            raise serializers.ValidationError(error.message_dict) from error
        action = "created" if instance is None else "updated"
        record_event(request.user, f"{self.entity_type}_{action}", self.entity_type, obj.pk)
        return Response(serializer.data, status=201 if instance is None else 200)



class EmployeeCreationRequestSerializer(serializers.ModelSerializer):
    requested_by_name = serializers.CharField(source="requested_by.employee.full_name", read_only=True, default=None)
    department_name = serializers.CharField(source="department.name", read_only=True, default=None)
    position_name = serializers.CharField(source="position.name", read_only=True, default=None)
    manager_name = serializers.CharField(source="manager.full_name", read_only=True, default=None)

    class Meta:
        model = EmployeeCreationRequest
        fields = ("id", "email", "full_name", "requested_by_name", "department_name", "position_name", "manager_name")


class EmployeeCreationRequests(StaffOnly, generics.ListCreateAPIView):
    serializer_class = EmployeeCreationRequestSerializer

    def get_queryset(self):
        requests = EmployeeCreationRequest.objects.filter(employee__isnull=True).select_related(
            "requested_by__employee", "department", "position", "manager",
        ).order_by("created_at", "pk")
        return requests if has_role(self.request.user, "admin") else requests.filter(requested_by=self.request.user)

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        if not has_role(request.user, "hr"):
            raise PermissionDenied("Запрос на создание сотрудника отправляет HR.")
        serializer = StaffEmployeeWrite(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = dict(serializer.validated_data)
        values["email"] = values["email"].lower()
        lock_hierarchy()
        if User.objects.filter(email__iexact=values["email"]).exists():
            raise serializers.ValidationError({"email": "Этот адрес уже используется."})
        if EmployeeCreationRequest.objects.filter(email__iexact=values["email"], employee__isnull=True).exists():
            raise serializers.ValidationError({"email": "Запрос на этот адрес уже ожидает обработки."})
        entry = EmployeeCreationRequest.objects.create(requested_by=request.user, **values)
        admin_ids = Employee.objects.filter(user__is_active=True, user__groups__name="admin").values_list("pk", flat=True)
        for admin_id in admin_ids:
            notify(admin_id, "employee_creation_requested", entry.pk, "Запрос на создание сотрудника",
                   f"/administration/employees?request={entry.pk}")
        for admin in User.objects.filter(is_active=True, groups__name='admin', employee__isnull=True):
            Notification.objects.get_or_create(account=admin, kind="employee_creation_requested", source_id=entry.pk,
                defaults={"title": "Запрос на создание сотрудника", "path": f"/administration/employees?request={entry.pk}"})
        record_event(request.user, "employee_creation_requested", "employee_creation_request", entry.pk)
        return Response(self.get_serializer(entry).data, status=status.HTTP_201_CREATED)


class CompleteEmployeeCreationRequest(StaffOnly, APIView):
    allowed_roles = ("admin",)

    @transaction.atomic
    def post(self, request, pk):
        lock_hierarchy()
        entry = get_object_or_404(EmployeeCreationRequest.objects.select_for_update(), pk=pk, employee__isnull=True)
        values = {field: getattr(entry, field) for field in ("email", "full_name", "department", "position", "manager")}
        employee, password = create_employee(request.user, values)
        entry.employee = employee
        entry.save(update_fields=["employee"])
        record_event(request.user, "employee_creation_completed", "employee_creation_request", entry.pk)
        return temporary_response(request, StaffEmployeeSerializer(employee).data, password, status.HTTP_201_CREATED)
