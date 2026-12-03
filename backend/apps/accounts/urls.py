from .avatar import AvatarView
from django.urls import path
from apps.organization.models import Department, Position
from .views import CsrfView, LoginView, LogoutView, MeView, ChangePasswordView, EmployeeDetailView, EmployeeSearchView

from .staff import (
    CompleteEmployeeCreationRequest, DepartmentWrite, DirectoryWriteView, EmployeeCreationRequests, PositionWrite,
    StaffDirectoryOptions, StaffEmployeeAccess, StaffEmployeeDetail, StaffEmployeeList,
)

departments = DirectoryWriteView.as_view(model=Department, serializer_class=DepartmentWrite, entity_type="department")
positions = DirectoryWriteView.as_view(model=Position, serializer_class=PositionWrite, entity_type="position")

urlpatterns = [
    path("employees/<int:pk>/avatar/", AvatarView.as_view()),
    path("administration/employee-requests/", EmployeeCreationRequests.as_view()),
    path("administration/employee-requests/<int:pk>/complete/", CompleteEmployeeCreationRequest.as_view()),
    path("administration/departments/", departments),
    path("administration/departments/<int:pk>/", departments),
    path("administration/positions/", positions),
    path("administration/positions/<int:pk>/", positions),
    path("administration/employees/", StaffEmployeeList.as_view()),
    path("administration/employees/options/", StaffDirectoryOptions.as_view()),
    path("administration/employees/<int:pk>/", StaffEmployeeDetail.as_view()),
    path("administration/employees/<int:pk>/access/", StaffEmployeeAccess.as_view()),
    path("auth/csrf/", CsrfView.as_view(), name="auth-csrf"),
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("auth/me/", MeView.as_view(), name="auth-me"),
    path("auth/change-password/", ChangePasswordView.as_view(), name="auth-change-password"),
    path("employees/search/", EmployeeSearchView.as_view(), name="employee-search"),
    path("employees/<int:pk>/", EmployeeDetailView.as_view(), name="employee-detail"),
]
