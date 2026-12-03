from django.db import migrations, models
import django.db.models.deletion
from django.core.validators import MinValueValidator, MaxValueValidator

def forwards_backfill_progress(apps, schema_editor):
    apps.get_model('idp', 'DevelopmentActivity').objects.filter(status='completed').update(progress=100)

class Migration(migrations.Migration):
    dependencies = [('idp', '0001_initial')]
    operations = [
        migrations.AddField(model_name='developmentplan', name='archived_at', field=models.DateTimeField(blank=True, null=True)),
        migrations.AddField(model_name='developmentgoal', name='priority', field=models.PositiveSmallIntegerField(choices=[(1, 'Высокий'), (2, 'Обычный'), (3, 'Низкий')], default=2)),
        migrations.AddField(model_name='developmentactivity', name='progress', field=models.PositiveSmallIntegerField(default=0, validators=[MinValueValidator(0), MaxValueValidator(100)])),
        migrations.AddField(model_name='developmentactivity', name='responsible', field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='development_activities', to='accounts.employee')),
        migrations.CreateModel(name='ActivityProgressEvent', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('from_status', models.CharField(max_length=24)),
            ('to_status', models.CharField(max_length=24)),
            ('progress', models.PositiveSmallIntegerField(validators=[MinValueValidator(0), MaxValueValidator(100)])),
            ('comment', models.TextField(blank=True)),
            ('created_at', models.DateTimeField(auto_now_add=True)),
            ('activity', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='progress_events', to='idp.developmentactivity')),
            ('actor', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='accounts.employee')),
        ], options={'db_table': 'development_activity_events', 'ordering': ('created_at', 'id')}),
        migrations.CreateModel(name='PlanStatusEvent', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('from_status', models.CharField(max_length=24, blank=True)),
            ('to_status', models.CharField(max_length=24)),
            ('comment', models.TextField(blank=True)),
            ('created_at', models.DateTimeField(auto_now_add=True)),
            ('plan', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='status_events', to='idp.developmentplan')),
            ('actor', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='accounts.employee')),
        ], options={'db_table': 'development_plan_status_events', 'ordering': ('created_at', 'id')}),
        migrations.AddIndex(model_name='planstatusevent', index=models.Index(fields=['plan', 'created_at'], name='plan_status_timeline_idx')),
        migrations.AddIndex(model_name='activityprogressevent', index=models.Index(fields=['activity', 'created_at'], name='activity_event_timeline_idx')),
        migrations.AddIndex(model_name='developmentplan', index=models.Index(fields=['employee', '-period_start'], name='idp_employee_period_idx')),
        migrations.AddIndex(model_name='developmentgoal', index=models.Index(fields=['plan', 'status'], name='idp_goal_plan_status_idx')),
        migrations.AddIndex(model_name='developmentactivity', index=models.Index(fields=['goal', 'status', 'due_at'], name='idp_activity_due_idx')),
        migrations.AddIndex(model_name='plandecision', index=models.Index(fields=['plan', '-created_at'], name='idp_decisions_timeline_idx')),
        migrations.AddIndex(model_name='goalevaluation', index=models.Index(fields=['goal', '-assessed_at'], name='idp_goal_evaluation_idx')),
        migrations.RunPython(forwards_backfill_progress, migrations.RunPython.noop),
        migrations.AddConstraint(model_name='developmentactivity', constraint=models.CheckConstraint(condition=models.Q(progress__gte=0, progress__lte=100), name='activity_progress_0_100')),
    ]
