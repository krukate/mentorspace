import string
from base64 import b64decode
from io import BytesIO
from xml.etree import ElementTree
from zipfile import ZipFile

from django.test import Client

from apps.accounts.models import Employee, EmployeeCreationRequest, User
from apps.audit.models import AuditEvent
from apps.communications.models import Notification
from apps.mentoring.models import MentoringPair
from tests.test_stage05_mentoring import domain, person, post

STAFF = "/api/v1/administration/"
EMPLOYEES = STAFF + "employees/"
REQUESTS = STAFF + "employee-requests/"


def patch(client, path, data):
    return client.patch(path, data, content_type="application/json")


def test_hr_manages_profiles_and_real_directory_options(client, domain):
    admin, _ = person("directory-admin@example.test", "admin")
    client.force_login(admin)
    parent = post(client, STAFF + "departments/", {"name": "Компания"}).json()["id"]
    department = post(client, STAFF + "departments/", {"name": "Проекты", "parent": parent}).json()["id"]
    assert patch(client, f"{STAFF}departments/{parent}/", {"parent": department}).status_code == 400
    position = post(client, STAFF + "positions/", {"name": "Инженер"}).json()["id"]
    assert patch(client, f"{STAFF}positions/{position}/", {"description": "Разработка"}).status_code == 200
    created = post(client, EMPLOYEES, {
        "full_name": "Демо Сотрудник", "email": "stage12@example.test", "department": department,
        "position": position, "manager": domain["m"].pk,
    })
    assert created.status_code == 201, created.content
    assert "no-store" in created["Cache-Control"].split(", ")
    result = created.json()
    assert result["roles"] == ["employee"] and result["manager_name"] == domain["m"].full_name
    assert post(client, EMPLOYEES, {"full_name": "Дубль", "email": "STAGE12@example.test"}).status_code == 400
    client.force_login(domain["hr"])
    assert post(client, STAFF + "positions/", {"name": "Новая"}).status_code == 403
    assert post(client, EMPLOYEES, {"full_name": "Новый", "email": "new@example.test"}).status_code == 403
    assert patch(client, f"{EMPLOYEES}{domain['m'].pk}/", {"manager": result["id"]}).status_code == 400
    assert patch(client, f"{EMPLOYEES}{result['id']}/", {"full_name": "Демо Инженер"}).status_code == 200
    assert patch(client, f"{EMPLOYEES}{result['id']}/", {"roles": ["admin"]}).status_code == 400
    listing = client.get(EMPLOYEES, {"department": department, "position": position, "search": "инженер"}).json()
    assert listing["count"] == 1
    assert "temporary_password" not in listing["results"][0]
    assert "temporary_password" not in client.get(f"{EMPLOYEES}{result['id']}/").json()
    client.force_login(domain["mentor"])
    assert client.get(EMPLOYEES).status_code == 403
    assert client.get(EMPLOYEES + "options/").status_code == 403
    assert post(client, STAFF + "positions/", {"name": "Чужая"}).status_code == 403


def test_temporary_password_required_then_deactivation_preserves_history(client, domain):
    admin, _ = person("password-admin@example.test", "admin")
    client.force_login(admin)
    created = post(client, EMPLOYEES, {"full_name": "DEMO", "email": "activate@example.test"}).json()
    new_employee = Employee.objects.get(pk=created["id"])
    pair = MentoringPair.objects.create(program=domain["prog"], mentor=domain["m"], mentee=new_employee, assigned_by=domain["h"])
    worker = Client()
    login = "/api/v1/auth/login/"
    change = "/api/v1/auth/change-password/"
    data = {"email": created["email"], "password": created["temporary_password"]}
    initial = data["password"]
    assert len(initial) == 8
    for group in (string.ascii_uppercase, string.ascii_lowercase, string.digits, string.punctuation):
        assert any(character in group for character in initial)
    assert post(worker, login, data).json()["must_change_password"] is True
    assert worker.get("/api/v1/auth/me/").status_code == 200
    assert worker.get("/api/v1/mentoring/programs/").json()["error"]["code"] == "password_change_required"
    own_password = "Better-private-passphrase!784"
    assert post(worker, change, {"current_password": data["password"], "new_password": data["password"]}).status_code == 400
    assert post(worker, change, {"new_password": own_password}).status_code == 200
    assert post(worker, change, {"new_password": data["password"]}).status_code == 400
    assert worker.get("/api/v1/mentoring/programs/").status_code == 200

    access = f"{EMPLOYEES}{new_employee.pk}/access/"
    assert post(client, access, {"is_active": False}).json()["is_active"] is False
    assert worker.get("/api/v1/auth/me/").status_code == 403
    restored = post(client, access, {"is_active": True})
    assert restored.status_code == 200 and "no-store" in restored["Cache-Control"].split(", ")
    assert restored.json()["temporary_password"] != data["password"]
    assert worker.get("/api/v1/auth/me/").status_code == 403
    assert MentoringPair.objects.filter(pk=pair.pk, mentee=new_employee).exists()
    assert not AuditEvent.objects.exclude(metadata={}).filter(entity_type="employee").exists()


def test_role_control_keeps_own_and_privileged_accounts_safe(client, domain):
    admin, admin_employee = person("stage12-admin@example.test", "admin")
    employee_access = f"{EMPLOYEES}{domain['t'].pk}/access/"
    client.force_login(domain["hr"])
    assert post(client, employee_access, {"roles": ["admin"]}).status_code == 403
    assert post(client, employee_access, {"reset_password": True}).status_code == 403
    assert post(client, employee_access, {"is_active": False}).status_code == 403
    assert post(client, f"{EMPLOYEES}{admin_employee.pk}/access/", {"reset_password": True}).status_code == 403
    client.force_login(admin)
    assert post(client, f"{EMPLOYEES}{admin_employee.pk}/access/", {"is_active": False}).status_code == 403
    changed = post(client, employee_access, {"roles": ["employee", "mentor"]})
    assert changed.status_code == 200, changed.content
    assert changed.json()["roles"] == ["employee", "mentor"]
    assert AuditEvent.objects.filter(action="employee_roles_changed", actor=admin).count() == 1


def test_hr_request_notifies_admin_and_can_be_completed_once(client, domain):
    admin, admin_employee = person("request-admin@example.test", "admin")
    client.force_login(domain["hr"])
    payload = {"email": "DEMO-request@example.test", "full_name": "Новый сотрудник", "manager": domain["m"].pk}
    response = post(client, REQUESTS, payload)
    assert response.status_code == 201, response.content
    entry = response.json()
    assert "temporary_password" not in entry
    assert not User.objects.filter(email=entry["email"]).exists()
    assert post(client, REQUESTS, {**payload, "email": entry["email"]}).status_code == 400
    notice = Notification.objects.get(recipient=admin_employee, kind="employee_creation_requested")
    assert notice.source_id == entry["id"]
    assert notice.path == f"/administration/employees?request={entry['id']}"
    url = f"{REQUESTS}{entry['id']}/complete/"
    assert post(client, url).status_code == 403
    client.force_login(domain["mentee"])
    assert client.get(REQUESTS).status_code == 403
    client.force_login(admin)
    assert client.get(REQUESTS).json()["results"] == [entry]
    assert post(client, EMPLOYEES, payload).status_code == 400
    response = post(client, url)
    assert response.status_code == 201, response.content
    result = response.json()
    assert "no-store" in response["Cache-Control"].split(", ")
    assert result["manager"] == domain["m"].pk and result["roles"] == ["employee"]
    employee = Employee.objects.get(pk=result["id"])
    assert employee.user.must_change_password and employee.user.check_password(result["temporary_password"])
    assert EmployeeCreationRequest.objects.get(pk=entry["id"]).employee == employee
    assert client.get(REQUESTS).json()["count"] == 0
    assert post(client, url).status_code == 404


def test_issued_access_document_contains_current_credentials_only_for_admin(client, domain):
    admin, _ = person("document-admin@example.test", "admin")
    payload = {"email": "manager@workflow.demo", "full_name": "Ирина <Волкова> & Ко"}
    client.force_login(domain["hr"])
    assert post(client, EMPLOYEES + "?credentials=docx", payload).status_code == 403
    client.force_login(admin)
    response = post(client, EMPLOYEES + "?credentials=docx", payload)
    assert response.status_code == 201
    employee_id = response.json()["id"]
    access = f"{EMPLOYEES}{employee_id}/access/?credentials=docx"
    user = Employee.objects.get(pk=employee_id).user

    def check_document(issued):
        assert "no-store" in issued["Cache-Control"]
        assert "temporary_password" not in issued.json()
        with ZipFile(BytesIO(b64decode(issued.json()["access_document"]))) as doc:
            root = ElementTree.fromstring(doc.read("word/document.xml"))
        ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        fields = dict([cell.find(".//w:t", ns).text for cell in row.findall("w:tc", ns)]
                      for row in root.findall(".//w:tr", ns))
        assert fields["ФИО"] == payload["full_name"]
        assert fields["Электронная почта"] == payload["email"]
        assert fields["Ник"] == "manager"
        assert len(fields["Временный пароль"]) == 8
        user.refresh_from_db()
        assert user.check_password(fields["Временный пароль"])

    check_document(response)
    check_document(post(client, access, {"reset_password": True}))
    assert "access_document" not in client.get(f"{EMPLOYEES}{employee_id}/").json()

def test_card_saves_roles_and_profile_together(client, domain):
    admin, _ = person("card-admin@example.test", "admin")
    employee = domain["t"]
    client.force_login(admin)
    url = f"{EMPLOYEES}{employee.pk}/"
    assert patch(client, url, {"full_name": "", "roles": ["mentor"]}).status_code == 400
    assert not employee.user.groups.filter(name="mentor").exists()
    response = patch(client, url, {"full_name": "Наставник", "roles": ["mentor"]})
    assert response.status_code == 200
    assert response.json()["full_name"] == "Наставник" and response.json()["roles"] == ["mentor"]
