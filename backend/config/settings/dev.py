from .base import *  # noqa: F403,F401

DEBUG = env_bool("DJANGO_DEBUG", True)
ALLOWED_HOSTS = ALLOWED_HOSTS or ["localhost", "127.0.0.1", "backend"]
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
