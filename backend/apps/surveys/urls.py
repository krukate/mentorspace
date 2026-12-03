from django.urls import path
from . import views
from .feedback import PairFeedbackList, PublishTaskFeedback
urlpatterns = [
    path('surveys/pairs/<int:pair_id>/feedback/', PairFeedbackList.as_view()),
    path('surveys/tasks/<int:task_id>/feedback/', PublishTaskFeedback.as_view()),
    path('surveys/assignments/',views.AssignmentList.as_view(),name='survey-assignments'),
    path('surveys/assignments/<int:pk>/cancel/',views.AssignmentCancel.as_view(),name='survey-assignment-cancel'),
    path('surveys/access-grants/',views.AccessGrantList.as_view(),name='survey-grants'),
    path('surveys/access-grants/<int:pk>/revoke/',views.AccessGrantRevoke.as_view(),name='survey-grant-revoke'),
    path('surveys/templates/',views.TemplateList.as_view(),name='survey-templates'),
    path('surveys/templates/<int:pk>/',views.TemplateDetail.as_view(),name='survey-template'),
    path('surveys/templates/<int:template_id>/questions/',views.QuestionList.as_view(),name='survey-questions'),
    path('surveys/templates/<int:template_id>/questions/<int:pk>/',views.QuestionDetail.as_view(),name='survey-question'),
    path('surveys/comparison/',views.SurveyComparison.as_view(),name='survey-comparison'),
    path('surveys/responses/',views.ResponseList.as_view(),name='survey-responses'),
    path('surveys/responses/<int:pk>/',views.ResponseDetail.as_view(),name='survey-response'),
]
