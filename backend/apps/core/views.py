from django.db import connections, DatabaseError
from django.http import JsonResponse
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

class HealthView(APIView):
    """Readiness probe, including PostgreSQL connectivity; no private details."""
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        try:
            with connections["default"].cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
        except DatabaseError:
            return Response({"status": "unavailable"}, status=503)
        return Response({"status": "ok"})


def csrf_failure(request, reason=""):
    return JsonResponse({"error": {"code": "csrf_failed", "details": "CSRF-токен отсутствует или недействителен"}}, status=403)
