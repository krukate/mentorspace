from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

LEVEL_VALIDATORS = [MinValueValidator(1), MaxValueValidator(5)]

class Competency(models.Model):
    code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=200)
    type = models.CharField(max_length=40)
    description = models.TextField(null=True, blank=True)

    class Meta:
        db_table = 'competencies'
        ordering = ('name', 'id')

    def __str__(self):
        return self.name

class PositionCompetency(models.Model):
    position = models.ForeignKey('organization.Position', on_delete=models.PROTECT, related_name='competency_requirements')
    competency = models.ForeignKey(Competency, on_delete=models.PROTECT, related_name='position_requirements')
    required_level = models.PositiveSmallIntegerField(validators=LEVEL_VALIDATORS)

    class Meta:
        db_table = 'position_competencies'
        constraints = [models.UniqueConstraint(fields=['position', 'competency'], name='unique_position_competency'), models.CheckConstraint(condition=models.Q(required_level__gte=1, required_level__lte=5), name='position_competency_level_1_5')]

class AssessmentSession(models.Model):
    employee = models.ForeignKey('accounts.Employee', on_delete=models.PROTECT, related_name='assessments')
    evaluator = models.ForeignKey('accounts.Employee', on_delete=models.PROTECT, null=True, blank=True, related_name='evaluations_made')
    assessment_type = models.CharField(max_length=24)
    phase = models.CharField(max_length=20, choices=[('baseline', 'Начальная'), ('followup', 'Повторная')])
    assessed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'assessment_sessions'
        ordering = ('-assessed_at', '-id')

class AssessmentScore(models.Model):
    assessment = models.ForeignKey(AssessmentSession, on_delete=models.PROTECT, related_name='scores')
    competency = models.ForeignKey(Competency, on_delete=models.PROTECT)
    level = models.PositiveSmallIntegerField(validators=LEVEL_VALIDATORS)
    comment = models.TextField(null=True, blank=True)

    class Meta:
        db_table = 'assessment_scores'
        constraints = [models.UniqueConstraint(fields=['assessment', 'competency'], name='unique_assessment_competency'), models.CheckConstraint(condition=models.Q(level__gte=1, level__lte=5), name='assessment_score_level_1_5')]
