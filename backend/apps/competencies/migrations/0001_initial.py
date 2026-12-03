from django.db import migrations, models
import django.db.models.deletion
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db.models import Q


class Migration(migrations.Migration):
    initial = True
    dependencies = [('organization', '0001_initial'), ('accounts', '0002_employee_login_attempt')]
    operations = [
        migrations.CreateModel(
            name='Competency',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('code', models.CharField(max_length=40, unique=True)),
                ('name', models.CharField(max_length=200)),
                ('type', models.CharField(max_length=40)),
                ('description', models.TextField(null=True, blank=True))
            ],
            options={'db_table': 'competencies', 'ordering': ('name', 'id')},
        ),
        migrations.CreateModel(
            name='PositionCompetency',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('position', models.ForeignKey('organization.Position', on_delete=models.PROTECT, related_name='competency_requirements')),
                ('competency', models.ForeignKey('competencies.Competency', on_delete=models.PROTECT, related_name='position_requirements')),
                ('required_level', models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)]))
            ],
            options={'db_table': 'position_competencies'},
        ),
        migrations.AddConstraint(model_name='positioncompetency', constraint=models.UniqueConstraint(fields=['position', 'competency'], name='unique_position_competency')),
        migrations.AddConstraint(model_name='positioncompetency', constraint=models.CheckConstraint(condition=models.Q(required_level__gte=1, required_level__lte=5), name='position_competency_level_1_5')),
        migrations.CreateModel(
            name='AssessmentSession',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('employee', models.ForeignKey('accounts.Employee', on_delete=models.PROTECT, related_name='assessments')),
                ('evaluator', models.ForeignKey('accounts.Employee', on_delete=models.PROTECT, null=True, blank=True, related_name='evaluations_made')),
                ('assessment_type', models.CharField(max_length=24)),
                ('phase', models.CharField(max_length=20, choices=[('baseline', 'Начальная'), ('followup', 'Повторная')])),
                ('assessed_at', models.DateTimeField(auto_now_add=True))
            ],
            options={'db_table': 'assessment_sessions', 'ordering': ('-assessed_at', '-id')},
        ),
        migrations.CreateModel(
            name='AssessmentScore',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('assessment', models.ForeignKey('competencies.AssessmentSession', on_delete=models.PROTECT, related_name='scores')),
                ('competency', models.ForeignKey('competencies.Competency', on_delete=models.PROTECT)),
                ('level', models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])),
                ('comment', models.TextField(null=True, blank=True))
            ],
            options={'db_table': 'assessment_scores'},
        ),
        migrations.AddConstraint(model_name='assessmentscore', constraint=models.UniqueConstraint(fields=['assessment', 'competency'], name='unique_assessment_competency')),
        migrations.AddConstraint(model_name='assessmentscore', constraint=models.CheckConstraint(condition=models.Q(level__gte=1, level__lte=5), name='assessment_score_level_1_5')),
    ]
