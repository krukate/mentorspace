from uuid import uuid4

from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.db.models import Q

def generate_program_code():
    return f"MP-{uuid4().hex.upper()}"


class MentoringProgram(models.Model):
    code = models.CharField(max_length=40, unique=True, default=generate_program_code)
    title = models.CharField(max_length=240)
    program_type = models.CharField(max_length=40)
    description = models.TextField(blank=True)
    objectives = models.TextField(blank=True)
    requirements = models.TextField(blank=True)
    responsible = models.ForeignKey('accounts.Employee', null=True, blank=True, on_delete=models.PROTECT, related_name='managed_mentoring_programs')
    publish_pairs_at = models.DateTimeField(null=True, blank=True, db_index=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=24, default='draft')
    class Meta:
        db_table = 'mentoring_programs'
        constraints = [models.CheckConstraint(condition=Q(end_date__isnull=True) | Q(end_date__gte=models.F('start_date')), name='program_period_order')]

class ProgramStage(models.Model):
    program = models.ForeignKey(MentoringProgram, on_delete=models.PROTECT, related_name='stages')
    stage_order = models.PositiveIntegerField()
    title = models.CharField(max_length=200)
    is_required = models.BooleanField(default=True)
    description = models.TextField(blank=True)
    class Meta:
        db_table = 'program_stages'
        constraints = [models.UniqueConstraint(fields=['program','stage_order'], name='unique_program_stage_order')]
        ordering = ('stage_order',)

class MentorProfile(models.Model):
    employee = models.OneToOneField('accounts.Employee', on_delete=models.PROTECT, related_name='mentor_profile')
    specialization = models.CharField(max_length=200, null=True, blank=True)
    capacity = models.PositiveSmallIntegerField(default=0)
    is_available = models.BooleanField(default=False)
    experience = models.TextField(blank=True)
    class Meta:
        db_table = 'mentor_profiles'

class MentorCompetency(models.Model):
    mentor_profile = models.ForeignKey(MentorProfile, on_delete=models.PROTECT, related_name='competencies')
    competency = models.ForeignKey('competencies.Competency', on_delete=models.PROTECT)
    proficiency_level = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    class Meta:
        db_table = 'mentor_competencies'
        constraints = [models.UniqueConstraint(fields=['mentor_profile','competency'], name='unique_mentor_competency'), models.CheckConstraint(condition=Q(proficiency_level__gte=1, proficiency_level__lte=5), name='mentor_competency_level_1_5')]

class ProgramParticipant(models.Model):
    program = models.ForeignKey(MentoringProgram, on_delete=models.PROTECT, related_name='participants')
    employee = models.ForeignKey('accounts.Employee', on_delete=models.PROTECT)
    role = models.CharField(max_length=16, choices=[('mentor','Наставник'),('mentee','Наставляемый')])
    status = models.CharField(max_length=24, default='active')
    request_text = models.TextField(null=True, blank=True)
    consent_recorded_at = models.DateTimeField(null=True, blank=True)
    consent_reference = models.CharField(max_length=255, null=True, blank=True)
    class Meta:
        db_table = 'program_participants'
        constraints = [models.UniqueConstraint(fields=['program','employee','role'], name='unique_program_participant_role')]

class MentoringPair(models.Model):
    program = models.ForeignKey(MentoringProgram, on_delete=models.PROTECT, related_name='pairs')
    mentor = models.ForeignKey('accounts.Employee', on_delete=models.PROTECT, related_name='mentor_pairs')
    mentee = models.ForeignKey('accounts.Employee', on_delete=models.PROTECT, related_name='mentee_pairs')
    assigned_by = models.ForeignKey('accounts.Employee', on_delete=models.PROTECT, related_name='assigned_pairs')
    status = models.CharField(max_length=24, default='active')
    started_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    end_reason = models.TextField(null=True, blank=True)
    class Meta:
        db_table = 'mentoring_pairs'
        constraints = [models.UniqueConstraint(fields=['program','mentee'], condition=Q(status='active'), name='one_active_pair_per_program_mentee'), models.CheckConstraint(condition=~Q(mentor=models.F('mentee')), name='mentor_not_mentee')]

class PairStage(models.Model):
    pair = models.ForeignKey(MentoringPair, on_delete=models.PROTECT, related_name='pair_stages')
    stage = models.ForeignKey(ProgramStage, on_delete=models.PROTECT)
    status = models.CharField(max_length=24, default='pending')
    completed_at = models.DateTimeField(null=True, blank=True)
    class Meta:
        db_table = 'pair_stages'
        constraints = [models.UniqueConstraint(fields=['pair','stage'], name='unique_pair_stage')]

class MentoringSession(models.Model):
    pair = models.ForeignKey(MentoringPair, on_delete=models.PROTECT, related_name='sessions')
    planned_at = models.DateTimeField()
    actual_at = models.DateTimeField(null=True, blank=True)
    topic = models.CharField(max_length=240, blank=True)
    agenda = models.TextField(blank=True)
    format = models.CharField(max_length=24, choices=[('online','Онлайн'),('offline','Очно'),('hybrid','Смешанный')], default='online')
    status = models.CharField(max_length=24, default='scheduled')
    outcome_summary = models.TextField(null=True, blank=True)
    class Meta:
        db_table = 'mentoring_sessions'

class VisibleTasks(models.Manager):
    def get_queryset(self):
        return super().get_queryset().exclude(status='deleted')


class MentoringTask(models.Model):
    objects = VisibleTasks()
    pair = models.ForeignKey(MentoringPair, on_delete=models.PROTECT, related_name='tasks')
    title = models.CharField(max_length=240)
    description = models.TextField()
    acceptance_criteria = models.TextField(null=True, blank=True)
    due_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=24, default='assigned')
    goal = models.ForeignKey('idp.DevelopmentGoal', on_delete=models.PROTECT, null=True, blank=True)
    activity = models.ForeignKey('idp.DevelopmentActivity', on_delete=models.PROTECT, null=True, blank=True)
    class Meta:
        db_table = 'mentoring_tasks'
        constraints = [models.CheckConstraint(condition=Q(goal__isnull=True) | Q(activity__isnull=True), name='mentoring_task_single_idp_link')]

class TaskSubmission(models.Model):
    task = models.ForeignKey(MentoringTask, on_delete=models.PROTECT, related_name='submissions')
    attempt_no = models.PositiveIntegerField()
    submitted_by = models.ForeignKey('accounts.Employee', on_delete=models.PROTECT)
    result_text = models.TextField()
    submitted_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        db_table = 'task_submissions'
        constraints = [models.UniqueConstraint(fields=['task','attempt_no'], name='unique_task_attempt')]

class TaskReview(models.Model):
    submission = models.OneToOneField(TaskSubmission, on_delete=models.PROTECT, related_name='review')
    reviewer = models.ForeignKey('accounts.Employee', on_delete=models.PROTECT)
    accepted = models.BooleanField()
    comment = models.TextField(null=True, blank=True)
    reviewed_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        db_table = 'task_reviews'

class MentoringEvent(models.Model):
    """Immutable audit trail for changes in programs, pairs, sessions and tasks."""
    actor = models.ForeignKey('accounts.Employee', on_delete=models.PROTECT)
    program = models.ForeignKey(MentoringProgram, null=True, blank=True, on_delete=models.PROTECT, related_name='events')
    pair = models.ForeignKey(MentoringPair, null=True, blank=True, on_delete=models.PROTECT, related_name='events')
    event_type = models.CharField(max_length=48)
    details = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'mentoring_events'
        ordering = ('created_at', 'pk')
