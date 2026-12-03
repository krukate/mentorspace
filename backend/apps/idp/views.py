from django.db import transaction
from django.db.models import Exists, OuterRef, Q
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.accounts.permissions import has_role
from .models import DevelopmentPlan, DevelopmentGoal, DevelopmentActivity
from .serializers import PlanSerializer, GoalSerializer, ActivitySerializer, VersionSerializer, EvaluationSerializer, DecisionSerializer
from apps.audit.services import record_event
from apps.competencies.serializers import CompetencySerializer
from . import services

class PlanPagination(PageNumberPagination):
    page_size = 15
    page_size_query_param = 'page_size'
    max_page_size = 100

def visible_plans(user):
    qs = DevelopmentPlan.objects.select_related('employee__manager', 'pair__mentor').prefetch_related('goals__activities__progress_events', 'status_events')
    if has_role(user, 'hr', 'admin'):
        return qs
    rule = Q(employee__user=user)
    if has_role(user, 'manager'):
        rule |= Q(employee__manager__user=user)
    return qs.exclude(pair__status="planned").filter(rule | Q(pair__mentor__user=user)).exclude(
        (Q(pair__isnull=False, status="draft") & ~Q(pair__mentor__user=user)) |
        (Q(pair__isnull=False, status__in=['revision', 'pending_approval']) &
         ~Q(pair__mentor__user=user) & ~Q(employee__manager__user=user))
    )

def get_plan(request, pk):
    return get_object_or_404(visible_plans(request.user), pk=pk)

class PlanList(generics.ListAPIView):
    serializer_class = PlanSerializer
    pagination_class = PlanPagination
    def get_queryset(self):
        qs = visible_plans(self.request.user).order_by('-created_at','-id')
        params = self.request.query_params
        scope = params.get('scope', 'all')
        if scope == 'mine':
            qs = qs.filter(employee__user=self.request.user)
        elif scope == 'reports':
            if not has_role(self.request.user, 'manager'):
                raise PermissionDenied('Список подчинённых доступен руководителю')
            qs = qs.filter(employee__manager__user=self.request.user)
        elif scope != 'all':
            raise ValidationError({'scope': 'Недопустимый список планов'})
        if params.get('overdue') == 'true':
            overdue = DevelopmentActivity.objects.filter(
                goal__plan_id=OuterRef('pk'), due_at__lt=timezone.localdate(),
            ).exclude(status='completed')
            qs = qs.filter(Exists(overdue))
        if params.get('status'):
            if params['status'] not in dict(DevelopmentPlan.STATUSES):
                raise ValidationError({'status':'Недопустимый статус'})
            qs = qs.filter(status=params['status'])
        if params.get('archived') in ('true','false'):
            qs = qs.filter(archived_at__isnull=params['archived']=='false')
        else:
            qs = qs.filter(archived_at__isnull=True)
        if params.get('employee'):
            try: qs = qs.filter(employee_id=int(params['employee']))
            except ValueError: raise ValidationError({'employee':'Ожидается идентификатор сотрудника'})
        if params.get('search'):
            term = params['search'][:100]
            qs = qs.filter(Q(employee__full_name__icontains=term) | Q(goals__title__icontains=term)).distinct()
        return qs

class PlanDetail(generics.RetrieveUpdateAPIView):
    serializer_class = PlanSerializer
    http_method_names = ('get','patch','head','options')
    def get_queryset(self):
        plans = visible_plans(self.request.user)
        return plans.select_for_update(of=('self',)) if self.request.method == 'PATCH' else plans
    @transaction.atomic
    def update(self, request, *args, **kwargs):
        return super().update(request, *args, **kwargs)
    @transaction.atomic
    def perform_update(self, serializer):
        services.require_edit(self.request.user, self.get_object())
        if any(getattr(serializer.instance, field) != value for field, value in serializer.validated_data.items()):
            changed = serializer.save()
            record_event(self.request.user, "idp_updated", "idp_plan", changed.pk)

class GoalList(generics.ListCreateAPIView):
    serializer_class = GoalSerializer
    pagination_class = None
    def _plan(self): return get_plan(self.request, self.kwargs['plan_id'])
    def get_queryset(self): return self._plan().goals.prefetch_related('activities')
    def get_serializer_context(self): return {**super().get_serializer_context(), 'plan': self._plan()}
    @transaction.atomic
    def perform_create(self, serializer):
        plan = self._plan(); services.require_edit(self.request.user, plan)
        goal = serializer.save(plan=plan)
        record_event(self.request.user, "idp_goal_created", "idp_goal", goal.pk)

class GoalDetail(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = GoalSerializer
    http_method_names = ('get','patch','delete','head','options')
    def get_queryset(self): return DevelopmentGoal.objects.filter(plan__in=visible_plans(self.request.user))
    @transaction.atomic
    def perform_update(self, serializer):
        services.require_edit(self.request.user, self.get_object().plan)
        if any(getattr(serializer.instance, field) != value for field, value in serializer.validated_data.items()):
            changed = serializer.save()
            record_event(self.request.user, "idp_goal_updated", "idp_goal", changed.pk)
    @transaction.atomic
    def perform_destroy(self, instance):
        services.require_edit(self.request.user, instance.plan)
        if instance.activities.exists() or instance.evaluations.exists():
            raise ValidationError('Нельзя удалить цель с мероприятиями или оценками')
        entity_id = instance.pk
        instance.delete()
        record_event(self.request.user, "idp_goal_deleted", "idp_goal", entity_id)

class ActivityList(generics.ListCreateAPIView):
    serializer_class = ActivitySerializer
    pagination_class = None
    def _goal(self):
        return get_object_or_404(DevelopmentGoal.objects.filter(plan__in=visible_plans(self.request.user)), pk=self.kwargs['goal_id'])
    def get_queryset(self): return self._goal().activities.prefetch_related('progress_events')
    def get_serializer_context(self): return {**super().get_serializer_context(), 'goal': self._goal()}
    @transaction.atomic
    def perform_create(self, serializer):
        goal = self._goal(); services.require_edit(self.request.user, goal.plan)
        activity = serializer.save(goal=goal)
        record_event(self.request.user, "idp_activity_created", "idp_activity", activity.pk)

class ActivityDetail(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = ActivitySerializer
    http_method_names = ('get','patch','delete','head','options')
    def get_queryset(self): return DevelopmentActivity.objects.filter(goal__plan__in=visible_plans(self.request.user)).prefetch_related('progress_events')
    @transaction.atomic
    def perform_update(self, serializer):
        services.require_edit(self.request.user, self.get_object().goal.plan)
        if any(getattr(serializer.instance, field) != value for field, value in serializer.validated_data.items()):
            changed = serializer.save()
            record_event(self.request.user, "idp_activity_updated", "idp_activity", changed.pk)
    @transaction.atomic
    def perform_destroy(self, instance):
        services.require_edit(self.request.user, instance.goal.plan)
        if instance.progress_events.exists():
            raise ValidationError('Мероприятие с историей выполнения удалять нельзя')
        entity_id = instance.pk
        instance.delete()
        record_event(self.request.user, "idp_activity_deleted", "idp_activity", entity_id)

class PlanAction(APIView):
    def post(self, request, pk, action):
        get_plan(request, pk)
        if action == 'submit': updated = services.submit(pk, request.user)
        elif action == 'approve': updated = services.decide(pk, request.user, True, request.data.get('comment',''))
        elif action == 'return': updated = services.decide(pk, request.user, False, request.data.get('comment',''))
        elif action == 'start-revision': updated = services.start_revision(pk, request.user)
        elif action == 'complete': updated = services.complete(pk, request.user)
        elif action == 'archive': updated = services.archive(pk, request.user)
        else: raise Http404
        return Response(PlanSerializer(updated).data)

class Versions(APIView):
    def get(self, request, pk, version_no=None):
        plan = get_plan(request, pk)
        versions = plan.versions.order_by('version_no')
        if version_no is not None:
            return Response(VersionSerializer(get_object_or_404(versions, version_no=version_no)).data)
        return Response(VersionSerializer(versions, many=True).data)

class Decisions(APIView):
    def get(self, request, pk):
        plan = get_plan(request, pk)
        return Response(DecisionSerializer(plan.decisions.order_by('-created_at'), many=True).data)

class Evaluate(APIView):
    def post(self, request, pk):
        goal = get_object_or_404(DevelopmentGoal.objects.select_related('plan__employee__manager').filter(plan__in=visible_plans(request.user)), pk=pk)
        value = services.evaluate(goal, request.user, request.data.get('result'), request.data.get('comment',''))
        return Response(EvaluationSerializer(value).data, status=status.HTTP_201_CREATED)

class GoalEvaluations(APIView):
    def get(self, request, pk):
        goal = get_object_or_404(DevelopmentGoal.objects.filter(plan__in=visible_plans(request.user)), pk=pk)
        return Response(EvaluationSerializer(goal.evaluations.order_by('-assessed_at'), many=True).data)

class UpdateActivity(APIView):
    def post(self, request, pk):
        activity = get_object_or_404(DevelopmentActivity.objects.filter(goal__plan__in=visible_plans(request.user)), pk=pk)
        result = services.update_activity(activity.pk, request.user, status=request.data.get('status'), progress=request.data.get('progress'), comment=request.data.get('comment',''), result_summary=request.data.get('result_summary',''))
        return Response(ActivitySerializer(result).data)

class CompleteActivity(APIView):
    def post(self, request, pk):
        activity = get_object_or_404(DevelopmentActivity.objects.filter(goal__plan__in=visible_plans(request.user)), pk=pk)
        result = services.update_activity(activity.pk, request.user, status='completed', progress=100, result_summary=request.data.get('result_summary',''), comment=request.data.get('comment',''))
        return Response(ActivitySerializer(result).data)

class MyActivities(generics.ListAPIView):
    serializer_class = ActivitySerializer
    pagination_class = PlanPagination
    def get_queryset(self):
        employee = getattr(self.request.user, 'employee', None)
        if employee is None: return DevelopmentActivity.objects.none()
        qs = DevelopmentActivity.objects.filter(Q(goal__plan__employee=employee)|Q(responsible=employee),goal__plan__archived_at__isnull=True).distinct().select_related('goal__plan').prefetch_related('progress_events')
        status_value = self.request.query_params.get('status')
        qs = qs.exclude(goal__plan__pair__isnull=False, goal__plan__status='draft')
        if status_value: qs = qs.filter(status=status_value)
        if self.request.query_params.get('overdue') == 'true':
            from django.utils import timezone
            qs = qs.filter(due_at__lt=timezone.localdate()).exclude(status='completed')
        return qs.order_by('due_at','id')

class PlanCompetencies(generics.CreateAPIView):
    serializer_class = CompetencySerializer

    @transaction.atomic
    def perform_create(self, serializer):
        services.require_edit(self.request.user, get_plan(self.request, self.kwargs['pk']))
        serializer.save()
