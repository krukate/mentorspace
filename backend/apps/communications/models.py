from django.db import models


class MentoringMessage(models.Model):
    MAX_LENGTH = 4000

    pair = models.ForeignKey("mentoring.MentoringPair", on_delete=models.PROTECT, related_name="messages")
    sender = models.ForeignKey("accounts.Employee", on_delete=models.PROTECT)
    text = models.CharField(max_length=MAX_LENGTH)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "mentoring_messages"
        indexes = [models.Index(fields=["pair", "-created_at", "-id"], name="message_pair_timeline_idx")]
        constraints = [
            models.CheckConstraint(condition=models.Q(text__regex=r"[^[:space:]]"), name="message_text_nonblank"),
        ]


class Notification(models.Model):
    account = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.PROTECT)
    recipient = models.ForeignKey("accounts.Employee", null=True, blank=True, on_delete=models.PROTECT, related_name="notifications")
    kind = models.CharField(max_length=32)
    source_id = models.PositiveBigIntegerField()
    title = models.CharField(max_length=160)
    path = models.CharField(max_length=160)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "notifications"
        indexes = [
            models.Index(fields=["recipient", "-created_at", "-id"], name="notification_timeline_idx"),
            models.Index(fields=["recipient"], condition=models.Q(read_at__isnull=True), name="notification_unread_idx"),
        ]
        constraints = [
            models.CheckConstraint(condition=(models.Q(account__isnull=True, recipient__isnull=False) |
                                              models.Q(account__isnull=False, recipient__isnull=True)), name="notification_one_target"),
            models.UniqueConstraint(fields=["account", "kind", "source_id"], name="notification_account_once"),
            models.UniqueConstraint(fields=["recipient", "kind", "source_id"], name="notification_once"),
        ]
