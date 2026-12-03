"""Identity and employee records; role relations use Django auth.Group only."""
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Email is required")
        user = self.model(email=self.normalize_email(email.strip()).lower(), **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if extra_fields["is_staff"] is not True or extra_fields["is_superuser"] is not True:
            raise ValueError("Superuser requires is_staff=True and is_superuser=True")
        return self.create_user(email, password, **extra_fields)


class User(AbstractUser):
    username = None
    must_change_password = models.BooleanField(default=False)
    email = models.EmailField(unique=True)
    date_joined = models.DateTimeField(_("date joined"), default=timezone.now, db_column="created_at")
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []
    objects = UserManager()

    class Meta:
        db_table = "users"
        constraints = [models.UniqueConstraint(Lower("email"), name="users_email_case_insensitive_unique")]


class Employee(models.Model):
    user = models.OneToOneField(User, on_delete=models.PROTECT, related_name="employee")
    full_name = models.CharField(max_length=200)
    department = models.ForeignKey("organization.Department", null=True, blank=True, on_delete=models.PROTECT, related_name="employees")
    position = models.ForeignKey("organization.Position", null=True, blank=True, on_delete=models.PROTECT, related_name="employees")
    manager = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="reports")

    class Meta:
        db_table = "employees"

    def clean(self):
        super().clean()
        manager, seen = self.manager, {self.pk}
        while manager is not None:
            if manager.pk in seen:
                raise ValidationError({"manager": "Нельзя назначить себя или создать цикл подчинённости"})
            seen.add(manager.pk)
            manager = manager.manager

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return self.full_name


class LoginAttempt(models.Model):
    """Database-backed throttle across workers; hash of normalized email+IP, not raw PII."""
    key = models.CharField(max_length=64, unique=True)
    failures = models.PositiveSmallIntegerField(default=0)
    window_started = models.DateTimeField()

    class Meta:
        db_table = "auth_login_attempts"


class EmployeeCreationRequest(models.Model):
    email = models.EmailField()
    full_name = models.CharField(max_length=200)
    department = models.ForeignKey("organization.Department", null=True, blank=True, on_delete=models.PROTECT)
    position = models.ForeignKey("organization.Position", null=True, blank=True, on_delete=models.PROTECT)
    manager = models.ForeignKey(Employee, null=True, blank=True, on_delete=models.PROTECT)
    requested_by = models.ForeignKey(User, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    employee = models.OneToOneField(Employee, null=True, blank=True, on_delete=models.PROTECT, related_name="creation_request")

    class Meta:
        constraints = [
            models.UniqueConstraint(Lower("email"), condition=models.Q(employee__isnull=True), name="unique_pending_employee_request"),
        ]


class EmployeeAvatar(models.Model):
    employee = models.OneToOneField(Employee, primary_key=True, on_delete=models.CASCADE)
    image = models.BinaryField()
