from django.db import migrations, models
import django.db.models.deletion
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db.models import Q


class Migration(migrations.Migration):
    initial = True
    dependencies = [('accounts', '0002_employee_login_attempt'), ('competencies', '0001_initial')]
    operations = [
        migrations.CreateModel(
            name='DevelopmentPlan',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('employee', models.ForeignKey('accounts.Employee', on_delete=models.PROTECT, related_name='plans')),
                ('period_start', models.DateField()),
                ('period_end', models.DateField()),
                ('status', models.CharField(max_length=24, choices=[('draft', 'draft'), ('pending_approval', 'pending_approval'), ('revision', 'revision'), ('active', 'active'), ('completed', 'completed')], default='draft')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True))
            ],
            options={'db_table': 'development_plans'},
        ),
        migrations.AddConstraint(model_name='developmentplan', constraint=models.CheckConstraint(condition=models.Q(period_end__gte=models.F('period_start')), name='plan_period_order')),
        migrations.CreateModel(
            name='DevelopmentGoal',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('plan', models.ForeignKey('idp.DevelopmentPlan', on_delete=models.PROTECT, related_name='goals')),
                ('competency', models.ForeignKey('competencies.Competency', null=True, blank=True, on_delete=models.PROTECT)),
                ('title', models.CharField(max_length=240)),
                ('success_criteria', models.TextField()),
                ('target_level', models.PositiveSmallIntegerField(null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(5)])),
                ('deadline', models.DateField(null=True, blank=True)),
                ('status', models.CharField(max_length=24, default='planned'))
            ],
            options={'db_table': 'development_goals'},
        ),
        migrations.AddConstraint(model_name='developmentgoal', constraint=models.CheckConstraint(condition=models.Q(target_level__isnull=True) | models.Q(target_level__gte=1, target_level__lte=5), name='goal_target_level_1_5')),
        migrations.CreateModel(
            name='DevelopmentActivity',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('goal', models.ForeignKey('idp.DevelopmentGoal', on_delete=models.PROTECT, related_name='activities')),
                ('title', models.CharField(max_length=240)),
                ('activity_type', models.CharField(max_length=40)),
                ('due_at', models.DateField(null=True, blank=True)),
                ('status', models.CharField(max_length=24, default='planned')),
                ('result_summary', models.TextField(null=True, blank=True)),
                ('completed_at', models.DateTimeField(null=True, blank=True))
            ],
            options={'db_table': 'development_activities'},
        ),
        migrations.CreateModel(
            name='DevelopmentPlanVersion',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('plan', models.ForeignKey('idp.DevelopmentPlan', on_delete=models.PROTECT, related_name='versions')),
                ('version_no', models.PositiveIntegerField()),
                ('snapshot', models.JSONField()),
                ('approved_by', models.ForeignKey('accounts.Employee', on_delete=models.PROTECT)),
                ('approved_at', models.DateTimeField(auto_now_add=True))
            ],
            options={'db_table': 'development_plan_versions'},
        ),
        migrations.AddConstraint(model_name='developmentplanversion', constraint=models.UniqueConstraint(fields=['plan', 'version_no'], name='unique_plan_version')),
        migrations.CreateModel(
            name='PlanDecision',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('plan', models.ForeignKey('idp.DevelopmentPlan', on_delete=models.PROTECT, related_name='decisions')),
                ('reviewer', models.ForeignKey('accounts.Employee', on_delete=models.PROTECT)),
                ('decision', models.CharField(max_length=24, choices=[('approved', 'Утверждено'), ('returned', 'Возвращено')])),
                ('comment', models.TextField(null=True, blank=True)),
                ('created_at', models.DateTimeField(auto_now_add=True))
            ],
            options={'db_table': 'plan_decisions'},
        ),
        migrations.CreateModel(
            name='GoalEvaluation',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('goal', models.ForeignKey('idp.DevelopmentGoal', on_delete=models.PROTECT, related_name='evaluations')),
                ('evaluator', models.ForeignKey('accounts.Employee', on_delete=models.PROTECT)),
                ('result', models.CharField(max_length=24, choices=[('achieved', 'Достигнута'), ('partial', 'Частично'), ('not_achieved', 'Не достигнута')])),
                ('comment', models.TextField(null=True, blank=True)),
                ('assessed_at', models.DateTimeField(auto_now_add=True))
            ],
            options={'db_table': 'goal_evaluations'},
        ),
    ]
