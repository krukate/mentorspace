from django.db import transaction
from django.db.models import Prefetch, Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, serializers
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Employee
from apps.accounts.permissions import has_role
from apps.communications.views import ReadMessagesSerializer
from django.utils import timezone
from apps.mentoring.models import MentoringTask
from apps.surveys.feedback import feedback_state
from apps.surveys.models import SurveyAssignment
from .models import PlanMessage
from .views import get_plan, visible_plans


def conversation_recipient(plan, user):
    employee = getattr(user, 'employee', None)
    if plan.pair_id and (plan.status == "draft" or plan.pair.status == "planned"):
        return None
    manager = plan.employee.manager
    if employee is None or manager is None:
        return None
    if employee.pk == plan.employee_id and has_role(manager.user, 'manager'):
        return manager.pk
    if employee.pk == manager.pk and has_role(user, 'manager'):
        return plan.employee_id
    return None


class PlanMessageSerializer(serializers.ModelSerializer):
    sender_name = serializers.CharField(source='sender.full_name', read_only=True)

    class Meta:
        model = PlanMessage
        fields = ('id', 'sender', 'sender_name', 'text', 'created_at', 'read_at')
        read_only_fields = ('sender', 'created_at', 'read_at')


class PlanConversation(generics.ListCreateAPIView):
    serializer_class = PlanMessageSerializer

    def recipient(self, plan):
        recipient = conversation_recipient(plan, self.request.user)
        if recipient is None:
            raise PermissionDenied('Переписка доступна сотруднику и его непосредственному руководителю.')
        return recipient

    def get_queryset(self):
        plan = get_plan(self.request, self.kwargs['pk'])
        employee = getattr(self.request.user, 'employee', None)
        recipient = self.recipient(plan)
        return plan.messages.filter(
            Q(sender=employee, recipient_id=recipient) | Q(sender_id=recipient, recipient=employee),
        ).select_related('sender')

    @transaction.atomic
    def perform_create(self, serializer):
        plan = get_object_or_404(visible_plans(self.request.user).select_for_update(of=('self',)), pk=self.kwargs['pk'])
        employee = getattr(self.request.user, 'employee', None)
        plan.employee = Employee.objects.select_for_update().get(pk=plan.employee_id)
        recipient = self.recipient(plan)
        if plan.archived_at:
            raise ValidationError('В архивном ИПР переписка доступна для чтения.')
        serializer.save(plan=plan, sender=employee, recipient_id=recipient)


class PlanMessageRead(APIView):
    def post(self, request, pk):
        plan = get_plan(request, pk)
        peer = conversation_recipient(plan, request.user)
        if peer is None:
            raise PermissionDenied()
        form = ReadMessagesSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        updated = plan.messages.filter(sender_id=peer, recipient=request.user.employee, read_at__isnull=True,
                                       pk__in=form.validated_data["ids"]).update(read_at=timezone.now())
        return Response({"updated": updated})


class PlanMentoringOutcome(APIView):
    def get(self, request, pk):
        plan = get_plan(request, pk)
        employee = getattr(request.user, 'employee', None)
        viewer_id = getattr(employee, 'pk', None)
        tasks = MentoringTask.objects.filter(pair__mentee_id=plan.employee_id).filter(
            Q(goal__plan=plan) | Q(activity__goal__plan=plan),
        ).prefetch_related(Prefetch(
            'feedback_assignments', queryset=SurveyAssignment.objects.select_related('template', 'submission'),
        )).order_by('pk')
        return Response({
            'can_message': conversation_recipient(plan, request.user) is not None,
            'tasks': [{
                'id': task.pk, 'title': task.title, 'status': task.status, 'pair': task.pair_id,
                'feedback': feedback_state(task.feedback_assignments.all(), viewer_id),
            } for task in tasks],
        })


class DirectThread:
    def participants(self, lock=False):
        employees = Employee.objects.select_related('user')
        if lock:
            employees = employees.select_for_update(of=('self',))
        # Lock in a stable order on send so reassignment cannot race the relationship check.
        people = list(employees.filter(Q(user=self.request.user) | Q(pk=self.kwargs['pk'])).order_by('pk'))
        actor = next((person for person in people if person.user_id == self.request.user.pk), None)
        peer = next((person for person in people if person.pk == self.kwargs['pk']), None)
        if not actor or not peer or not peer.user.is_active or not (actor.manager_id == peer.pk or peer.manager_id == actor.pk):
            raise PermissionDenied('Чат доступен сотруднику и его непосредственному руководителю.')
        return actor, peer


class DirectConversation(DirectThread, generics.ListCreateAPIView):
    serializer_class = PlanMessageSerializer

    def get_queryset(self):
        actor, peer = self.participants()
        return PlanMessage.objects.filter(plan__isnull=True).filter(
            Q(sender=actor, recipient=peer) | Q(sender=peer, recipient=actor)).select_related('sender')

    @transaction.atomic
    def perform_create(self, serializer):
        actor, peer = self.participants(lock=True)
        serializer.save(sender=actor, recipient=peer)


class DirectMessageRead(DirectThread, APIView):
    def post(self, request, pk):
        actor, peer = self.participants()
        form = ReadMessagesSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        count = PlanMessage.objects.filter(plan__isnull=True, sender=peer, recipient=actor, read_at__isnull=True,
            pk__in=form.validated_data['ids']).update(read_at=timezone.now())
        return Response({'updated': count})
