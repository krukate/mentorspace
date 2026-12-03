from django.http import JsonResponse


class InitialPasswordMiddleware:
    allowed = {
        "/api/v1/auth/csrf/", "/api/v1/auth/login/", "/api/v1/auth/logout/",
        "/api/v1/auth/me/", "/api/v1/auth/change-password/",
    }

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if (
            request.path_info.startswith(("/api/", "/admin/"))
            and request.path_info not in self.allowed
            and request.user.is_authenticated
            and request.user.must_change_password
        ):
            return JsonResponse(
                {"error": {"code": "password_change_required", "details": "Смените временный пароль."}},
                status=403,
            )
        return self.get_response(request)
