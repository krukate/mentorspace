from django.db import transaction
from django.db.models import Q, Count, F
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, serializers, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.pagination import CursorPagination
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.mentoring.models import MentoringPair

from .models import MentoringMessage, Notification



class MessageSerializer(serializers.ModelSerializer):
    text = serializers.CharField(max_length=MentoringMessage.MAX_LENGTH)

    class Meta:
        model = MentoringMessage
        fields = ("id", "sender", "text", "created_at", "read_at")
        read_only_fields = ("id", "sender", "created_at", "read_at")

    def validate(self, attrs):
        if set(self.initial_data) - {"text"}:
            raise serializers.ValidationError("Допустимо только поле «text».")
        return attrs


class ReadMessagesSerializer(serializers.Serializer):
    ids = serializers.ListField(child=serializers.IntegerField(min_value=1, max_value=2**63 - 1), max_length=25)


class MessageHistoryPagination(CursorPagination):
    page_size = 25
    ordering = "-id"


class PrivateConversation:
    def pair(self, *, lock=False):
        user_id = self.request.user.pk
        pairs = MentoringPair.objects.exclude(status="planned").filter(Q(mentor__user_id=user_id) | Q(mentee__user_id=user_id))
        if lock:
            pairs = pairs.select_for_update(of=("self",))
        return get_object_or_404(pairs, pk=self.kwargs["pair_id"])

    def incoming(self):
        return self.pair().messages.filter(read_at__isnull=True).exclude(sender__user_id=self.request.user.pk)


class PairMessages(PrivateConversation, generics.ListCreateAPIView):
    serializer_class = MessageSerializer
    pagination_class = MessageHistoryPagination

    def get_queryset(self):
        return self.pair().messages.all()

    def get_throttles(self):
        return [ScopedRateThrottle()] if self.request.method == "POST" else super().get_throttles()

    throttle_scope = "pair_message_send"

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        pair = self.pair(lock=True)
        if pair.status != "active":
            raise PermissionDenied("Переписка завершённой пары доступна только для чтения.")
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        message = serializer.save(pair=pair, sender=request.user.employee)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class PairMessageRead(PrivateConversation, APIView):
    def post(self, request, pair_id):
        incoming = self.incoming()
        serializer = ReadMessagesSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated = incoming.filter(pk__in=serializer.validated_data["ids"]).update(read_at=timezone.now())
        return Response({"updated": updated})


class PairMessageUnread(PrivateConversation, APIView):
    def get(self, request, pair_id):
        return Response({"count": self.incoming().count()})


class ChatList(APIView):
    def get(self, request):
        from apps.idp.views import visible_plans
        from apps.accounts.permissions import has_role

        employee = getattr(request.user, 'employee', None)
        if not employee:
            return Response([])
        pairs = MentoringPair.objects.exclude(status="planned").filter(
            Q(mentor=employee) | Q(mentee=employee)
        ).select_related("mentor", "mentee", "program").annotate(
            unread=Count("messages", filter=Q(messages__read_at__isnull=True) & ~Q(messages__sender=employee)),
        )
        chats = []
        for pair in pairs:
            peer = pair.mentee if pair.mentor_id == employee.pk else pair.mentor
            chats.append({"kind": "pair", "id": pair.pk, "peer_id": peer.pk, "name": peer.full_name, "context": pair.program.title,
                          "active": pair.status == "active", "unread": pair.unread})
        from apps.accounts.models import Employee
        from apps.idp.models import PlanMessage

        peers = Employee.objects.filter(user__is_active=True).filter(Q(pk=employee.manager_id) | Q(manager=employee))
        counts = dict(PlanMessage.objects.filter(plan__isnull=True, recipient=employee, read_at__isnull=True)
                      .values_list('sender').annotate(total=Count('pk')).order_by())
        for peer in peers:
            chats.append({"kind": "direct", "id": peer.pk, "peer_id": peer.pk, "name": peer.full_name,
                          "context": "Руководитель" if peer.pk == employee.manager_id else "Подчинённый",
                          "active": True, "unread": counts.get(peer.pk, 0)})
        rule = Q(employee=employee, employee__manager__user__is_active=True, employee__manager__user__groups__name='manager')
        if has_role(request.user, "manager"):
            rule |= Q(employee__manager=employee)
        plans = visible_plans(request.user).filter(rule).exclude(pair__status="planned").exclude(pair__isnull=False, status="draft").prefetch_related(None)
        incoming = Q(messages__recipient=employee, messages__read_at__isnull=True) & (
            Q(employee=employee, messages__sender_id=F('employee__manager_id')) |
            Q(employee__manager=employee, messages__sender_id=F('employee_id'))
        )
        for plan in plans.annotate(unread=Count("messages", filter=incoming, distinct=True)):
            peer = plan.employee.manager if employee.pk == plan.employee_id else plan.employee
            chats.append({"kind": "plan", "id": plan.pk, "peer_id": peer.pk, "name": peer.full_name, "context": f"ИПР №{plan.pk}",
                          "active": not bool(plan.archived_at), "unread": plan.unread})
        return Response(sorted(chats, key=lambda chat: (-chat["unread"], chat["name"], chat["id"])))


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ("id", "kind", "title", "path", "created_at", "read_at")


class OwnNotifications:
    def get_queryset(self):
        return Notification.objects.filter(Q(recipient__user=self.request.user) | Q(account=self.request.user)).exclude(kind__in=("message_received", "plan_message_received"))


class NotificationList(OwnNotifications, generics.ListAPIView):
    serializer_class = NotificationSerializer

    def get_queryset(self):
        notifications = super().get_queryset().order_by("-created_at", "-id")
        unread = self.request.query_params.get("unread")
        if unread not in (None, "true", "false"):
            raise serializers.ValidationError({"unread": "Укажите true или false."})
        return notifications if unread is None else notifications.filter(read_at__isnull=unread == "true")


class NotificationCount(OwnNotifications, APIView):
    def get(self, request):
        return Response({"count": self.get_queryset().filter(read_at__isnull=True).count()})


class NotificationRead(OwnNotifications, APIView):
    def post(self, request, pk=None):
        notifications = self.get_queryset()
        if pk is not None:
            notification = get_object_or_404(notifications, pk=pk)
            notifications = notifications.filter(pk=notification.pk)
        updated = notifications.filter(read_at__isnull=True).update(read_at=timezone.now())
        return Response({"updated": updated})
