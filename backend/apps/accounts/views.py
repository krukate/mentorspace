import hashlib
from datetime import timedelta
from django.conf import settings
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Q
from django.db.models.functions import Collate
from django.http import Http404
from django.middleware.csrf import get_token
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework import status
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied, Throttled, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import Employee, LoginAttempt, User
from .permissions import has_role, IsSelfOrAuthorizedStaff
from .serializers import ChangePasswordSerializer, EmployeeSerializer, LoginSerializer, current_user_payload


@method_decorator(ensure_csrf_cookie, name="dispatch")
class CsrfView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        get_token(request)
        return Response({"detail": "CSRF cookie set"})


@method_decorator(csrf_protect, name="dispatch")
class LoginView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        data = LoginSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        email = data.validated_data["email"].strip().lower()
        # X-Forwarded-For is untrusted; direct REMOTE_ADDR only.
        ip = request.META.get("REMOTE_ADDR", "")
        digest = hashlib.sha256(f"{settings.SECRET_KEY}:{email}:{ip}".encode()).hexdigest()
        now = timezone.now()
        # Database row locking ensures throttling across workers.
        with transaction.atomic():
            attempt, _ = LoginAttempt.objects.select_for_update().get_or_create(key=digest, defaults={"window_started": now})
            if now - attempt.window_started >= timedelta(minutes=15):
                attempt.failures = 0
                attempt.window_started = now
            if attempt.failures >= 5:
                raise Throttled(wait=900)
            user = authenticate(request, email=email, password=data.validated_data["password"])
            if user is None or not user.is_active:
                attempt.failures += 1
                attempt.save(update_fields=["failures", "window_started"])
                # Raising within atomic would roll back the throttle increment.
                invalid = True
            else:
                attempt.failures = 0
                attempt.window_started = now
                attempt.save(update_fields=["failures", "window_started"])
                invalid = False
        if invalid:
            raise AuthenticationFailed("Неверный email или пароль")
        login(request, user)
        return Response(current_user_payload(user))


@method_decorator(csrf_protect, name="dispatch")
class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(current_user_payload(request.user))


@method_decorator(csrf_protect, name="dispatch")
class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        data = ChangePasswordSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        user = User.objects.select_for_update().get(pk=request.user.pk)
        current = data.validated_data.get("current_password")
        first_login = user.must_change_password and user.password == request.user.password
        if not user.is_active or (current is None and not first_login) or (current is not None and not user.check_password(current)):
            raise ValidationError({"current_password": "Текущий пароль неверен"})
        if user.must_change_password and user.check_password(data.validated_data["new_password"]):
            raise ValidationError({"new_password": "Новый пароль должен отличаться от временного."})
        try:
            validate_password(data.validated_data["new_password"], user=user)
        except DjangoValidationError as error:
            raise ValidationError({"new_password": error.messages}) from error
        user.set_password(data.validated_data["new_password"])
        user.must_change_password = False
        user.save(update_fields=["password", "must_change_password"])
        update_session_auth_hash(request, user)
        return Response({"detail": "Пароль изменён"})



class EmployeeSearchView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        from apps.mentoring.models import MentoringPair

        employee = getattr(request.user, "employee", None)
        if has_role(request.user, "hr", "admin"):
            qs = Employee.objects.all()
        elif request.query_params.get("scope") == "survey_assignments":
            from apps.surveys.recipients import survey_mentees

            if not has_role(request.user, "mentor") or employee is None:
                raise PermissionDenied("Поиск получателей анкет недоступен.")
            qs = survey_mentees(employee)
        elif request.query_params.get("scope") == "assessments":
            if not has_role(request.user, "manager") or employee is None:
                raise PermissionDenied("Список оцениваемых сотрудников недоступен.")
            qs = Employee.objects.filter(manager=employee)
        elif has_role(request.user, "mentor") and employee is not None:
            mentee_ids = MentoringPair.objects.filter(
                mentor=employee, status="active"
            ).values("mentee_id")
            qs = Employee.objects.filter(pk__in=mentee_ids)
        else:
            raise PermissionDenied("Поиск сотрудников недоступен")

        search = request.query_params.get("search", "").strip()
        if search:
            qs = qs.alias(search_name=Collate("full_name", "und-x-icu")).filter(search_name__icontains=search)

        qs = qs.order_by("full_name", "pk")[:50]
        return Response(EmployeeSerializer(qs, many=True).data)

class EmployeeDetailView(APIView):
    permission_classes = [IsAuthenticated, IsSelfOrAuthorizedStaff]

    def get(self, request, pk):
        # Object visibility is restricted at queryset level to avoid enumeration.
        queryset = Employee.objects.select_related("user", "manager", "manager__user", "department", "position")
        if has_role(request.user, "hr", "admin"):
            pass
        elif has_role(request.user, "manager"):
            queryset = queryset.filter(Q(user=request.user) | Q(manager__user=request.user))
        else:
            queryset = queryset.filter(user=request.user)
        obj = queryset.filter(pk=pk).first()
        if obj is None:
            raise Http404
        self.check_object_permissions(request, obj)
        return Response(EmployeeSerializer(obj).data)
