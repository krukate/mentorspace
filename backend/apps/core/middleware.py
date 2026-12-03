from django.utils.cache import patch_cache_control


class PrivateApiCacheMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.path_info.startswith("/api/") and request.path_info != "/api/v1/health/":
            patch_cache_control(response, private=True, no_store=True)
        return response
