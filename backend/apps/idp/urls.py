from django.urls import path
from . import views
from .workflow import DirectConversation, DirectMessageRead, PlanMessageRead, PlanConversation, PlanMentoringOutcome
urlpatterns = [
    path('chats/direct/<int:pk>/', DirectConversation.as_view()),
    path('chats/direct/<int:pk>/read/', DirectMessageRead.as_view()),
    path("plans/<int:pk>/conversation/read/", PlanMessageRead.as_view()),
    path('plans/<int:pk>/competencies/', views.PlanCompetencies.as_view()),
    path('plans/', views.PlanList.as_view()),
    path('plans/<int:pk>/', views.PlanDetail.as_view()),
    path('plans/<int:plan_id>/goals/', views.GoalList.as_view()),
    path('goals/<int:pk>/', views.GoalDetail.as_view()),
    path('goals/<int:goal_id>/activities/', views.ActivityList.as_view()),
    path('activities/<int:pk>/complete/', views.CompleteActivity.as_view()),
    path('activities/<int:pk>/', views.ActivityDetail.as_view()),
    path('goals/<int:pk>/evaluate/', views.Evaluate.as_view()),
    path('plans/<int:pk>/decisions/', views.Decisions.as_view()),
    path('my-development-activities/', views.MyActivities.as_view()),
    path('activities/<int:pk>/progress/', views.UpdateActivity.as_view()),
    path('goals/<int:pk>/evaluations/', views.GoalEvaluations.as_view()),
    path('plans/<int:pk>/versions/', views.Versions.as_view()),
    path('plans/<int:pk>/versions/<int:version_no>/', views.Versions.as_view()),
    path('plans/<int:pk>/conversation/', PlanConversation.as_view()),
    path('plans/<int:pk>/mentoring-outcome/', PlanMentoringOutcome.as_view()),
    path('plans/<int:pk>/<str:action>/', views.PlanAction.as_view()),
]
