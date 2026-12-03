from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from tests.test_stage05_mentoring import domain
from tests.test_stage071_assignments import scenario


def test_avatar_upload_and_ownership(client, scenario):
    owner = scenario["mentor"]
    url = f"/api/v1/employees/{owner.employee.pk}/avatar/"
    client.force_login(owner)
    assert client.get(url).status_code == 204
    image = BytesIO()
    Image.new("RGB", (400, 300), "red").save(image, "PNG")
    assert client.post(url, {"avatar": SimpleUploadedFile("avatar.png", image.getvalue())}).status_code == 204
    assert client.post(url, {"avatar": SimpleUploadedFile("invalid.jpg", b"invalid")}).status_code == 400
    client.force_login(scenario["pupil"])
    result = Image.open(BytesIO(client.get(url).content))
    assert result.size == (256, 256)
    assert result.format == "JPEG"
    assert client.post(url, {"avatar": SimpleUploadedFile("other.png", image.getvalue())}).status_code == 403
