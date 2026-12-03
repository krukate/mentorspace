import re
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape
from zipfile import ZipFile

from rest_framework.exceptions import ValidationError


TEMPLATE = Path(__file__).with_name("documents") / "employee_access.docx"
FIELD = re.compile(r"\{\{(full_name|email|nickname|password)\}\}")
INVALID_XML = re.compile(r"[^\x09\x0a\x0d\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")


def employee_access_document(full_name, email, password):
    values = {"full_name": full_name, "email": email, "nickname": email.rsplit("@", 1)[0], "password": password}
    if any(INVALID_XML.search(value) for value in values.values()):
        raise ValidationError("Данные карточки содержат недопустимый для Word управляющий символ.")
    result = BytesIO()
    with ZipFile(TEMPLATE) as template, ZipFile(result, "w") as document:
        for part in template.infolist():
            content = template.read(part)
            if part.filename == "word/document.xml":
                xml = content.decode("utf-8")
                content = FIELD.sub(lambda match: escape(values[match[1]]), xml).encode("utf-8")
            document.writestr(part, content)
    return result.getvalue()
