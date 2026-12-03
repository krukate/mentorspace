from django.urls import path
from .views import CompetencyList, RequirementList, AssessmentList, AssessmentDetail, CompetencyGap, CompetencyProfile
urlpatterns = [
    path('competencies/', CompetencyList.as_view(), name='competency-list'),
    path('position-competencies/', RequirementList.as_view(), name='position-competency-list'),
    path('assessments/', AssessmentList.as_view(), name='assessment-list'),
    path('assessments/<int:pk>/', AssessmentDetail.as_view(), name='assessment-detail'),
    path('employees/<int:employee_id>/competency-profile/', CompetencyProfile.as_view(), name='competency-profile'),
    path('employees/<int:employee_id>/competency-gap/', CompetencyGap.as_view(), name='competency-gap'),
]
