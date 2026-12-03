from django.urls import include, path
from .dashboard import Dashboard

urlpatterns = [
    path('dashboard/', Dashboard.as_view()),
    path("", include("apps.accounts.urls")),
    path("", include("apps.competencies.urls")),
    path("", include("apps.idp.urls")),
    path("", include("apps.communications.urls")),
    path("", include("apps.mentoring.urls")),
    path("", include("apps.surveys.urls")),
    path("", include("apps.analytics.urls")),
    path("", include("apps.audit.urls")),
]
