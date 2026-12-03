from django.db import models


class AuditEvent(models.Model):
    actor = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="audit_events")
    action = models.CharField(max_length=48)
    entity_type = models.CharField(max_length=32)
    entity_id = models.PositiveBigIntegerField()
    occurred_at = models.DateTimeField(auto_now_add=True)
    metadata = models.JSONField(default=dict)

    class Meta:
        db_table = "audit_events"
        ordering = ("-occurred_at", "-id")
        indexes = [
            models.Index(fields=["entity_type", "entity_id", "-occurred_at"], name="audit_entity_history_idx"),
            models.Index(fields=["-occurred_at", "-id"], name="audit_timeline_idx"),
            models.Index(fields=["action", "-occurred_at"], name="audit_action_history_idx"),
        ]
