from io import BytesIO

from django.http import HttpResponse
from PIL import Image, ImageOps, UnidentifiedImageError
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import EmployeeAvatar


class AvatarView(APIView):
    def get(self, request, pk):
        image = EmployeeAvatar.objects.filter(pk=pk).values_list("image", flat=True).first()
        response = HttpResponse(bytes(image), content_type="image/jpeg") if image else HttpResponse(status=204)
        response["Cache-Control"] = "private, no-store"
        return response

    def post(self, request, pk):
        if getattr(request.user, "employee", None) is None or request.user.employee.pk != pk:
            raise PermissionDenied()
        upload = request.FILES.get("avatar")
        if not upload or upload.size > 5 * 1024 * 1024:
            raise ValidationError("Выберите изображение размером до 5 МБ.")
        try:
            with Image.open(upload, formats=["JPEG", "PNG", "WEBP"]) as source:
                if source.width * source.height > 24_000_000:
                    raise ValidationError("Изображение слишком большое.")
                avatar = ImageOps.fit(ImageOps.exif_transpose(source).convert("RGB"), (256, 256))
                output = BytesIO()
                avatar.save(output, "JPEG", quality=88)
        except (OSError, ValueError, Image.DecompressionBombError, UnidentifiedImageError):
            raise ValidationError("Не удалось прочитать изображение.")
        EmployeeAvatar.objects.update_or_create(employee_id=pk, defaults={"image": output.getvalue()})
        return Response(status=204)
