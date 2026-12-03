from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.accounts.models import Employee
from apps.accounts.permissions import has_role
from .models import Competency, PositionCompetency, AssessmentSession, AssessmentScore
from .serializers import CompetencySerializer, RequirementSerializer, AssessmentSerializer


def can_view_employee(user, employee):
    return bool(user.is_authenticated and user.is_active and (employee.user_id == user.pk or has_role(user, 'hr', 'admin') or (has_role(user, 'manager') and employee.manager_id is not None and employee.manager.user_id == user.pk)))

def can_assess(user, employee):
    return bool(user.is_authenticated and user.is_active and (has_role(user, 'hr', 'admin') or (has_role(user, 'manager') and employee.manager_id is not None and employee.manager.user_id == user.pk)))

class StaffWrite(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.method in permissions.SAFE_METHODS or has_role(request.user, 'hr', 'admin')

class CompetencyList(generics.ListCreateAPIView):
    serializer_class = CompetencySerializer
    permission_classes = [permissions.IsAuthenticated, StaffWrite]
    queryset = Competency.objects.order_by("name", "pk")

class RequirementList(generics.ListCreateAPIView):
    serializer_class = RequirementSerializer
    permission_classes = [permissions.IsAuthenticated, StaffWrite]
    queryset = PositionCompetency.objects.select_related('position', 'competency').all()

class AssessmentList(generics.ListCreateAPIView):
    serializer_class = AssessmentSerializer

    def get_queryset(self):
        user = self.request.user
        qs = AssessmentSession.objects.select_related('employee', 'evaluator').prefetch_related('scores').all()
        if has_role(user, 'hr', 'admin'):
            return qs
        condition = Q(employee__user=user)
        if has_role(user, 'manager'):
            condition |= Q(employee__manager__user=user)
        return qs.filter(condition)

    def perform_create(self, serializer):
        from rest_framework.exceptions import PermissionDenied, ValidationError
        employee = serializer.validated_data['employee']
        if not can_assess(self.request.user, employee):
            raise PermissionDenied('Оценивать сотрудника может его руководитель или HR')
        evaluator = getattr(self.request.user, 'employee', None)
        if evaluator is None:
            raise ValidationError({'evaluator': 'У оценивающего нет профиля сотрудника'})
        serializer.save(evaluator=evaluator)

class AssessmentDetail(generics.RetrieveAPIView):
    serializer_class = AssessmentSerializer
    def get_queryset(self):
        return AssessmentList.get_queryset(self)

class CompetencyGap(APIView):
    def get(self, request, employee_id):
        employee = get_object_or_404(Employee.objects.select_related('manager'), pk=employee_id)
        if not can_view_employee(request.user, employee):
            from django.http import Http404
            raise Http404
        if not employee.position_id:
            return Response({'employee_id': employee.pk, 'results': []})
        requirements = PositionCompetency.objects.filter(position_id=employee.position_id).select_related('competency')
        latest = AssessmentScore.objects.filter(assessment__employee=employee).select_related('assessment').order_by('-assessment__assessed_at', '-assessment_id')
        observed = {}
        for score in latest:
            observed.setdefault(score.competency_id, score.level)
        return Response({'employee_id': employee.pk, 'results': [
            {'competency_id': req.competency_id, 'competency': req.competency.name,
             'required_level': req.required_level, 'observed_level': observed.get(req.competency_id),
             'gap': max(req.required_level - observed[req.competency_id], 0) if req.competency_id in observed else None}
            for req in requirements]})

class CompetencyProfile(APIView):
    """Current measured levels and their historical sessions, never invented levels."""
    def get(self, request, employee_id):
        employee = get_object_or_404(Employee.objects.select_related('manager'), pk=employee_id)
        if not can_view_employee(request.user, employee):
            from django.http import Http404
            raise Http404
        sessions = AssessmentSession.objects.filter(employee=employee).prefetch_related('scores__competency').order_by('-assessed_at','-id')
        latest = {}
        history = []
        for session in sessions:
            scores = []
            for score in session.scores.all():
                latest.setdefault(score.competency_id, {'competency_id':score.competency_id,'name':score.competency.name,'level':score.level,'assessment_id':session.pk})
                scores.append({'competency_id':score.competency_id,'level':score.level,'comment':score.comment})
            history.append({'assessment_id':session.pk,'phase':session.phase,'assessment_type':session.assessment_type,'assessed_at':session.assessed_at,'scores':scores})
        return Response({'employee_id':employee.pk,'current':list(latest.values()),'history':history})
