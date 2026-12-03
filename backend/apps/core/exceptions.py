"""Uniform DRF error envelope; unexpected failures are not exposed to clients."""
import logging
from rest_framework.views import exception_handler
from rest_framework.response import Response

logger = logging.getLogger(__name__)

def api_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        logger.exception("Unhandled API error", exc_info=(type(exc), exc, exc.__traceback__))
        return Response({"error": {"code": "server_error", "details": "Внутренняя ошибка сервера"}}, status=500)
    original = response.data
    code = getattr(exc, "default_code", "request_error")
    response.data = {"error": {"code": str(code), "details": original}}
    return response
