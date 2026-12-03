from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

class DevelopmentPlan(models.Model):
    STATUSES = [(v,v) for v in ('draft','pending_approval','revision','active','completed')]
    employee = models.ForeignKey('accounts.Employee', on_delete=models.PROTECT, related_name='plans')
    pair = models.OneToOneField("mentoring.MentoringPair", null=True, blank=True, on_delete=models.PROTECT, related_name="development_plan")
    period_start = models.DateField()
    period_end = models.DateField()
    status = models.CharField(max_length=24, choices=STATUSES, default='draft')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    archived_at = models.DateTimeField(null=True, blank=True)
    class Meta:
        db_table = 'development_plans'
        indexes = [models.Index(fields=['employee', '-period_start'], name='idp_employee_period_idx')]
        constraints = [models.CheckConstraint(condition=models.Q(period_end__gte=models.F('period_start')), name='plan_period_order')]

class DevelopmentGoal(models.Model):
    plan = models.ForeignKey(DevelopmentPlan, on_delete=models.PROTECT, related_name='goals')
    competency = models.ForeignKey('competencies.Competency', null=True, blank=True, on_delete=models.PROTECT)
    title = models.CharField(max_length=240)
    success_criteria = models.TextField()
    share_with_mentor = models.BooleanField(default=False)
    target_level = models.PositiveSmallIntegerField(null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(5)])
    deadline = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=24, default='planned')
    priority = models.PositiveSmallIntegerField(default=2, choices=[(1, 'Высокий'), (2, 'Обычный'), (3, 'Низкий')])
    class Meta:
        db_table = 'development_goals'
        indexes = [models.Index(fields=['plan', 'status'], name='idp_goal_plan_status_idx')]
        constraints = [models.CheckConstraint(condition=models.Q(target_level__isnull=True) | models.Q(target_level__gte=1, target_level__lte=5), name='goal_target_level_1_5')]

class DevelopmentActivity(models.Model):
    goal = models.ForeignKey(DevelopmentGoal, on_delete=models.PROTECT, related_name='activities')
    title = models.CharField(max_length=240)
    activity_type = models.CharField(max_length=40)
    due_at = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=24, default='planned')
    result_summary = models.TextField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    responsible = models.ForeignKey('accounts.Employee', on_delete=models.PROTECT, null=True, blank=True, related_name='development_activities')
    progress = models.PositiveSmallIntegerField(default=0, validators=[MinValueValidator(0), MaxValueValidator(100)])
    class Meta:
        db_table = 'development_activities'
        indexes = [models.Index(fields=['goal', 'status', 'due_at'], name='idp_activity_due_idx')]
        constraints = [models.CheckConstraint(condition=models.Q(progress__gte=0, progress__lte=100), name='activity_progress_0_100')]

class DevelopmentPlanVersion(models.Model):
    plan = models.ForeignKey(DevelopmentPlan, on_delete=models.PROTECT, related_name='versions')
    version_no = models.PositiveIntegerField()
    snapshot = models.JSONField()
    approved_by = models.ForeignKey('accounts.Employee', on_delete=models.PROTECT)
    approved_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        db_table = 'development_plan_versions'
        constraints = [models.UniqueConstraint(fields=['plan','version_no'], name='unique_plan_version')]

class PlanDecision(models.Model):
    plan = models.ForeignKey(DevelopmentPlan, on_delete=models.PROTECT, related_name='decisions')
    reviewer = models.ForeignKey('accounts.Employee', on_delete=models.PROTECT)
    decision = models.CharField(max_length=24, choices=[('approved','Утверждено'),('returned','Возвращено')])
    comment = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        db_table = 'plan_decisions'
        indexes = [models.Index(fields=['plan', '-created_at'], name='idp_decisions_timeline_idx')]

class GoalEvaluation(models.Model):
    goal = models.ForeignKey(DevelopmentGoal, on_delete=models.PROTECT, related_name='evaluations')
    evaluator = models.ForeignKey('accounts.Employee', on_delete=models.PROTECT)
    result = models.CharField(max_length=24, choices=[('achieved','Достигнута'),('partial','Частично'),('not_achieved','Не достигнута')])
    comment = models.TextField(null=True, blank=True)
    assessed_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        db_table = 'goal_evaluations'
        indexes = [models.Index(fields=['goal', '-assessed_at'], name='idp_goal_evaluation_idx')]

class ActivityProgressEvent(models.Model):
    """Append-only history of milestone updates, independent of approved plan snapshots."""
    activity = models.ForeignKey(DevelopmentActivity, on_delete=models.PROTECT, related_name='progress_events')
    actor = models.ForeignKey('accounts.Employee', on_delete=models.PROTECT)
    from_status = models.CharField(max_length=24)
    to_status = models.CharField(max_length=24)
    progress = models.PositiveSmallIntegerField(validators=[MinValueValidator(0), MaxValueValidator(100)])
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'development_activity_events'
        ordering = ('created_at', 'id')
        indexes = [models.Index(fields=['activity', 'created_at'], name='activity_event_timeline_idx')]

class PlanStatusEvent(models.Model):
    """Append-only history of workflow transitions, not a substitute for approved snapshots."""
    plan = models.ForeignKey(DevelopmentPlan, on_delete=models.PROTECT, related_name='status_events')
    actor = models.ForeignKey('accounts.Employee', on_delete=models.PROTECT)
    from_status = models.CharField(max_length=24, blank=True)
    to_status = models.CharField(max_length=24)
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'development_plan_status_events'
        ordering = ('created_at', 'id')
        indexes = [models.Index(fields=['plan', 'created_at'], name='plan_status_timeline_idx')]


class PlanMessage(models.Model):
    plan = models.ForeignKey(DevelopmentPlan, null=True, blank=True, on_delete=models.PROTECT, related_name='messages')
    sender = models.ForeignKey('accounts.Employee', on_delete=models.PROTECT, related_name='+')
    read_at = models.DateTimeField(null=True, blank=True)
    recipient = models.ForeignKey('accounts.Employee', on_delete=models.PROTECT, related_name='+')
    text = models.CharField(max_length=4000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-pk',)
