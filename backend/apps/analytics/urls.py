from django.urls import path

from .views import MentoringReport, ReportOptions

urlpatterns = [
    path("analytics/mentoring/options/", ReportOptions.as_view()),
    path("analytics/mentoring/", MentoringReport.as_view(), name="mentoring-report"),
    path("analytics/mentoring/export/", MentoringReport.as_view(export_csv=True), name="mentoring-report-export"),
]
