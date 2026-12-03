"""Survey methodology and immutable submitted answers (stage 06)."""
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q, F


class SurveyTemplate(models.Model):
    created_by = models.ForeignKey('accounts.Employee', null=True, blank=True, on_delete=models.PROTECT, related_name='created_survey_templates')
    title = models.CharField(max_length=240)
    target_role = models.CharField(max_length=40, choices=[('employee','Сотрудник'),('mentor','Наставник'),('mentee','Наставляемый'),('all','Все участники')])
    purpose = models.TextField()
    is_active = models.BooleanField(default=False)
    feedback_role = models.CharField(max_length=8, null=True, unique=True)

    class Meta:
        db_table = 'survey_templates'
        ordering = ('-id',)


class SurveyQuestion(models.Model):
    template = models.ForeignKey(SurveyTemplate, on_delete=models.PROTECT, related_name='questions')
    position = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    question_text = models.TextField()
    answer_type = models.CharField(max_length=24, choices=[('scale','Шкала'),('numeric','Число'),('text','Текст')])
    scale_min = models.SmallIntegerField(null=True, blank=True)
    scale_max = models.SmallIntegerField(null=True, blank=True)

    class Meta:
        db_table = 'survey_questions'
        ordering = ('position','pk')
        constraints = [
            models.UniqueConstraint(fields=('template','position'), name='survey_unique_question_position'),
            models.CheckConstraint(condition=Q(position__gte=1), name='survey_question_positive_position'),
            models.CheckConstraint(condition=(Q(answer_type='scale', scale_min__isnull=False, scale_max__isnull=False, scale_max__gte=F('scale_min')) | Q(answer_type__in=['text','numeric'], scale_min__isnull=True, scale_max__isnull=True)), name='survey_question_scale_bounds'),
        ]


class SurveyResponse(models.Model):
    template = models.ForeignKey(SurveyTemplate, on_delete=models.PROTECT, related_name='responses')
    respondent = models.ForeignKey('accounts.Employee', on_delete=models.PROTECT, related_name='survey_responses')
    program = models.ForeignKey('mentoring.MentoringProgram', on_delete=models.PROTECT, null=True, blank=True)
    pair = models.ForeignKey('mentoring.MentoringPair', on_delete=models.PROTECT, null=True, blank=True)
    phase = models.CharField(max_length=20, choices=[('baseline','Первичная'),('followup','Повторная')], default='baseline')
    assignment = models.OneToOneField('SurveyAssignment', on_delete=models.PROTECT, null=True, blank=True, related_name='submission')
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'survey_responses'
        ordering = ('-submitted_at','-pk')
        indexes = [models.Index(fields=('respondent','phase','-submitted_at'), name='survey_respondent_phase_idx')]


class SurveyAnswer(models.Model):
    response = models.ForeignKey(SurveyResponse, on_delete=models.PROTECT, related_name='answers')
    question = models.ForeignKey(SurveyQuestion, on_delete=models.PROTECT)
    numeric_answer = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    text_answer = models.TextField(null=True, blank=True)

    class Meta:
        db_table = 'survey_answers'
        constraints = [
            models.UniqueConstraint(fields=('response','question'), name='survey_unique_response_question'),
            models.CheckConstraint(condition=(Q(numeric_answer__isnull=False, text_answer__isnull=True) | Q(numeric_answer__isnull=True, text_answer__isnull=False)), name='survey_answer_value_xor'),
        ]


class SurveyAssignment(models.Model):
    mentor_only = models.BooleanField(default=False)
    result_recipients = models.ManyToManyField('accounts.Employee', blank=True, related_name='survey_result_assignments')
    template = models.ForeignKey(SurveyTemplate, on_delete=models.PROTECT, related_name='assignments')
    assigned_by = models.ForeignKey('accounts.Employee', on_delete=models.PROTECT, related_name='assigned_surveys')
    respondent = models.ForeignKey('accounts.Employee', on_delete=models.PROTECT, related_name='survey_assignments')
    program = models.ForeignKey('mentoring.MentoringProgram', on_delete=models.PROTECT, null=True, blank=True)
    pair = models.ForeignKey('mentoring.MentoringPair', on_delete=models.PROTECT, null=True, blank=True)
    feedback_task = models.ForeignKey(
        'mentoring.MentoringTask', on_delete=models.PROTECT, null=True, related_name='feedback_assignments',
    )
    phase = models.CharField(max_length=20, choices=[('baseline','Первичная'),('followup','Повторная')])
    status = models.CharField(max_length=20, choices=[('pending','Ожидает'),('completed','Завершена'),('cancelled','Отменена')], default='pending')
    starts_at = models.DateTimeField(null=True, blank=True)
    due_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'survey_assignments'
        ordering = ('-created_at', '-pk')
        indexes = [models.Index(fields=['respondent','status'],name='survey_assign_inbox_idx')]
        constraints = [
            models.CheckConstraint(condition=Q(status__in=['pending','completed','cancelled']),name='survey_assignment_status_ck'),
            models.UniqueConstraint(
                fields=['feedback_task', 'respondent'], condition=Q(feedback_task__isnull=False, status__in=['pending', 'completed']),
                name='one_current_feedback_per_task_and_person',
            ),
        ]


class SurveyAccessGrant(models.Model):
    grantee = models.ForeignKey('accounts.Employee', on_delete=models.PROTECT, related_name='survey_access_received')
    respondent = models.ForeignKey('accounts.Employee', on_delete=models.PROTECT, related_name='survey_access_given')
    program = models.ForeignKey('mentoring.MentoringProgram', on_delete=models.PROTECT, null=True, blank=True)
    pair = models.ForeignKey('mentoring.MentoringPair', on_delete=models.PROTECT, null=True, blank=True)
    granted_by = models.ForeignKey('accounts.Employee', on_delete=models.PROTECT, related_name='survey_access_issued')
    can_view_answers = models.BooleanField(default=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'survey_access_grants'
        ordering = ('-created_at','-pk')
        constraints = [models.CheckConstraint(condition=~Q(grantee=models.F('respondent')),name='survey_grant_different_people')]
