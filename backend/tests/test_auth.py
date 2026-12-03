import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import Client
from django.urls import reverse
from apps.accounts.models import Employee
from apps.accounts.roles import ROLE_NAMES


@pytest.fixture
def user(db):
    return get_user_model().objects.create_user(email="worker@example.test", password="safe-password-783")


def api_login(client, email, password):
    client.get(reverse("auth-csrf"))
    return client.post(reverse("auth-login"), {"email": email, "password": password}, content_type="application/json")


@pytest.mark.django_db
def test_groups_created_after_migrate():
    assert set(ROLE_NAMES) <= set(Group.objects.values_list("name", flat=True))


@pytest.mark.django_db
def test_login_me_logout_and_password_not_returned(client, user):
    employee = Employee.objects.create(user=user, full_name="Тестовый Сотрудник")
    user.groups.add(Group.objects.get(name="employee"), Group.objects.get(name="mentor"))
    response = api_login(client, user.email, "safe-password-783")
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == user.email
    assert data["employee_id"] == employee.id
    assert data["roles"] == ["employee", "mentor"]
    assert "password" not in data
    assert client.get(reverse("auth-me")).status_code == 200
    assert client.post(reverse("auth-logout")).status_code == 204
    assert client.get(reverse("auth-me")).status_code in {401, 403}


@pytest.mark.django_db
def test_login_invalid_credentials_and_throttle(client, user):
    for _ in range(5):
        assert api_login(client, user.email, "wrong").status_code in {400, 401, 403}
    assert api_login(client, user.email, "safe-password-783").status_code == 429


@pytest.mark.django_db
def test_login_requires_csrf_even_if_anonymous(user):
    client = Client(enforce_csrf_checks=True)
    assert client.post(reverse("auth-login"), {"email": user.email, "password": "safe-password-783"}, content_type="application/json").status_code == 403
    assert api_login(client, user.email, "safe-password-783").status_code == 403  # Header required.
    client.get(reverse("auth-csrf"))
    token = client.cookies["csrftoken"].value
    assert client.post(reverse("auth-login"), {"email": user.email, "password": "safe-password-783"}, content_type="application/json", HTTP_X_CSRFTOKEN=token).status_code == 200


@pytest.mark.django_db
def test_change_password_and_preserve_session(client, user):
    assert api_login(client, user.email, "safe-password-783").status_code == 200
    response = client.post(reverse("auth-change-password"), {"current_password": "safe-password-783", "new_password": "much-stronger-password-362"}, content_type="application/json")
    assert response.status_code == 200
    assert client.get(reverse("auth-me")).status_code == 200
    user.refresh_from_db()
    assert user.check_password("much-stronger-password-362")


@pytest.mark.django_db
def test_employee_visibility_self_manager_hr_other(client, user):
    worker = Employee.objects.create(user=user, full_name="Worker")
    outsider = get_user_model().objects.create_user(email="stranger@example.test", password="password-for-stranger-111")
    outsider_employee = Employee.objects.create(user=outsider, full_name="Stranger")
    manager = get_user_model().objects.create_user(email="manager@example.test", password="password-for-manager-111")
    manager_employee = Employee.objects.create(user=manager, full_name="Manager")
    worker.manager = manager_employee
    worker.save()
    assert client.get(reverse("employee-detail", args=[worker.pk])).status_code in {401, 403}
    client.force_login(user)
    assert client.get(reverse("employee-detail", args=[worker.pk])).status_code == 200
    assert client.get(reverse("employee-detail", args=[outsider_employee.pk])).status_code == 404
    client.force_login(manager)
    manager.groups.add(Group.objects.get(name="manager"))
    assert client.get(reverse("employee-detail", args=[worker.pk])).status_code == 200
    assert client.get(reverse("employee-detail", args=[outsider_employee.pk])).status_code == 404
    client.force_login(outsider)
    assert client.get(reverse("employee-detail", args=[worker.pk])).status_code == 404
    outsider.groups.add(Group.objects.get(name="hr"))
    assert client.get(reverse("employee-detail", args=[worker.pk])).status_code == 200
    assert client.patch(reverse("employee-detail", args=[worker.pk]), {"manager": outsider_employee.pk}, content_type="application/json").status_code == 405


@pytest.mark.django_db
def test_employee_manager_cycle_rejected(user):
    from django.core.exceptions import ValidationError
    a = Employee.objects.create(user=user, full_name="A")
    other = get_user_model().objects.create_user(email="other@example.test", password="some-secure-pass-111")
    b = Employee.objects.create(user=other, full_name="B", manager=a)
    a.manager = b
    with pytest.raises(ValidationError):
        a.save()


@pytest.mark.django_db
def test_inactive_user_denied(client, user):
    user.is_active = False
    user.save()
    assert api_login(client, user.email, "safe-password-783").status_code in {400, 401, 403}
