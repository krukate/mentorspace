import pytest

from apps.communications.models import MentoringMessage
from apps.mentoring.models import MentoringPair
from tests.test_stage05_mentoring import domain, person, post


@pytest.fixture
def conversation(domain):
    return MentoringPair.objects.create(
        program=domain["prog"], mentor=domain["m"], mentee=domain["t"], assigned_by=domain["h"],
    )


@pytest.fixture
def url(conversation):
    return f"/api/v1/mentoring/pairs/{conversation.pk}/messages/"


def test_participants_can_send_read_and_acknowledge(client, domain, url):
    client.force_login(domain["mentor"])
    sent = post(client, url, {"text": "  Привет!  "})
    assert sent.status_code == 201
    message = sent.json()
    assert message["sender"] == domain["m"].pk
    assert message["text"] == "Привет!"
    assert post(client, url + "read/", {"ids": [message["id"]]}).json() == {"updated": 0}

    client.force_login(domain["mentee"])
    assert client.get(url).json()["results"] == [message]
    assert client.get(url + "unread/").json() == {"count": 1}
    assert post(client, url + "read/", {"ids": [message["id"]]}).json() == {"updated": 1}
    assert post(client, url + "read/", {"ids": [message["id"]]}).json() == {"updated": 0}
    assert client.get(url + "unread/").json() == {"count": 0}
    assert post(client, url, {"text": "Ответ"}).status_code == 201

    client.force_login(domain["mentor"])
    assert [row["text"] for row in client.get(url).json()["results"]] == ["Ответ", "Привет!"]


def test_nonparticipants_cannot_access_conversation(client, domain, conversation, url):
    admin, _ = person("admin-messages@test.local", "admin")
    other_pair = MentoringPair.objects.create(
        program=domain["prog"], mentor=domain["m"], mentee=domain["x"], assigned_by=domain["h"],
    )
    message = MentoringMessage.objects.create(pair=conversation, sender=domain["t"], text="Личное")
    for user in (domain["hr"], domain["stranger"], admin):
        client.force_login(user)
        assert client.get(url).status_code == 404
        assert client.get(url + "unread/").status_code == 404
        assert post(client, url, {"text": "Сообщение"}).status_code == 404
        assert post(client, url + "read/", {"ids": [message.pk]}).status_code == 404
    client.force_login(domain["mentor"])
    other_url = f"/api/v1/mentoring/pairs/{other_pair.pk}/messages/"
    assert post(client, other_url + "read/", {"ids": [message.pk]}).json() == {"updated": 0}
    message.refresh_from_db()
    assert message.read_at is None


def test_validation_and_closed_pair(client, domain, conversation, url):
    client.force_login(domain["mentor"])
    for payload in ({"text": " \t\n"}, {"text": "x" * 4001}, {"text": "x", "sender": domain["t"].pk}):
        assert post(client, url, payload).status_code == 400
    assert post(client, url, {"text": "История"}).status_code == 201
    assert post(client, url + "read/", {"ids": [2**63]}).status_code == 400
    conversation.status = "completed"
    conversation.save(update_fields=["status"])
    assert post(client, url, {"text": "Недопустимо"}).status_code == 403
    assert client.get(url).json()["results"][0]["text"] == "История"


def test_history_cursor_remains_stable_when_new_messages_arrive(client, domain, conversation, url):
    messages = MentoringMessage.objects.bulk_create([
        MentoringMessage(pair=conversation, sender=domain["m"], text=f"Сообщение {index}")
        for index in range(30)
    ])
    client.force_login(domain["mentor"])
    first = client.get(url).json()
    assert [row["id"] for row in first["results"]] == [message.pk for message in reversed(messages[5:])]
    assert post(client, url, {"text": "Новое"}).status_code == 201
    second = client.get(first["next"]).json()
    assert [row["id"] for row in second["results"]] == [message.pk for message in reversed(messages[:5])]
    assert second["next"] is None
