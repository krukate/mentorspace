from rest_framework import generics, serializers

from apps.accounts.permissions import HasAnyRole

from .models import AuditEvent


class AuditFilters(serializers.Serializer):
    action = serializers.CharField(max_length=48, required=False)
    entity_type = serializers.CharField(max_length=32, required=False)
    entity_id = serializers.IntegerField(min_value=1, max_value=2**63 - 1, required=False)
    start = serializers.DateField(required=False)
    end = serializers.DateField(required=False)

    def validate(self, attrs):
        if attrs.get("start") and attrs.get("end") and attrs["start"] > attrs["end"]:
            raise serializers.ValidationError({"end": "Окончание периода должно быть не раньше начала."})
        return attrs


class AuditEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditEvent
        fields = ("id", "actor", "action", "entity_type", "entity_id", "occurred_at", "metadata")


class AuditEventList(generics.ListAPIView):
    permission_classes = (HasAnyRole,)
    allowed_roles = ("hr", "admin")
    serializer_class = AuditEventSerializer

    def get_queryset(self):
        filters = AuditFilters(data=self.request.query_params)
        filters.is_valid(raise_exception=True)
        values = dict(filters.validated_data)
        if start := values.pop("start", None):
            values["occurred_at__date__gte"] = start
        if end := values.pop("end", None):
            values["occurred_at__date__lte"] = end
        return AuditEvent.objects.filter(**values)
