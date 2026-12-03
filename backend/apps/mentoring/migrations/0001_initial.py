from django.db import migrations, models
import django.db.models.deletion
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db.models import Q


class Migration(migrations.Migration):
    initial = True
    dependencies = [('accounts', '0002_employee_login_attempt'), ('competencies', '0001_initial'), ('idp', '0001_initial')]
    operations = [
        migrations.CreateModel(
            name='MentoringProgram',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('title', models.CharField(max_length=240)),
                ('program_type', models.CharField(max_length=40)),
                ('start_date', models.DateField()),
                ('end_date', models.DateField(null=True, blank=True)),
                ('status', models.CharField(max_length=24, default='draft'))
            ],
            options={'db_table': 'mentoring_programs'},
        ),
        migrations.AddConstraint(model_name='mentoringprogram', constraint=models.CheckConstraint(condition=Q(end_date__isnull=True) | Q(end_date__gte=models.F('start_date')), name='program_period_order')),
        migrations.CreateModel(
            name='ProgramStage',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('program', models.ForeignKey('mentoring.MentoringProgram', on_delete=models.PROTECT, related_name='stages')),
                ('stage_order', models.PositiveIntegerField()),
                ('title', models.CharField(max_length=200)),
                ('is_required', models.BooleanField(default=True))
            ],
            options={'db_table': 'program_stages', 'ordering': ('stage_order',)},
        ),
        migrations.AddConstraint(model_name='programstage', constraint=models.UniqueConstraint(fields=['program', 'stage_order'], name='unique_program_stage_order')),
        migrations.CreateModel(
            name='MentorProfile',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('employee', models.OneToOneField('accounts.Employee', on_delete=models.PROTECT, related_name='mentor_profile')),
                ('specialization', models.CharField(max_length=200, null=True, blank=True)),
                ('capacity', models.PositiveSmallIntegerField(default=0)),
                ('is_available', models.BooleanField(default=False))
            ],
            options={'db_table': 'mentor_profiles'},
        ),
        migrations.CreateModel(
            name='MentorCompetency',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('mentor_profile', models.ForeignKey('mentoring.MentorProfile', on_delete=models.PROTECT, related_name='competencies')),
                ('competency', models.ForeignKey('competencies.Competency', on_delete=models.PROTECT)),
                ('proficiency_level', models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)]))
            ],
            options={'db_table': 'mentor_competencies'},
        ),
        migrations.AddConstraint(model_name='mentorcompetency', constraint=models.UniqueConstraint(fields=['mentor_profile', 'competency'], name='unique_mentor_competency')),
        migrations.AddConstraint(model_name='mentorcompetency', constraint=models.CheckConstraint(condition=Q(proficiency_level__gte=1, proficiency_level__lte=5), name='mentor_competency_level_1_5')),
        migrations.CreateModel(
            name='ProgramParticipant',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('program', models.ForeignKey('mentoring.MentoringProgram', on_delete=models.PROTECT, related_name='participants')),
                ('employee', models.ForeignKey('accounts.Employee', on_delete=models.PROTECT)),
                ('role', models.CharField(max_length=16, choices=[('mentor', 'Наставник'), ('mentee', 'Наставляемый')])),
                ('status', models.CharField(max_length=24, default='active')),
                ('request_text', models.TextField(null=True, blank=True)),
                ('consent_recorded_at', models.DateTimeField(null=True, blank=True)),
                ('consent_reference', models.CharField(max_length=255, null=True, blank=True))
            ],
            options={'db_table': 'program_participants'},
        ),
        migrations.AddConstraint(model_name='programparticipant', constraint=models.UniqueConstraint(fields=['program', 'employee', 'role'], name='unique_program_participant_role')),
        migrations.CreateModel(
            name='MentoringPair',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('program', models.ForeignKey('mentoring.MentoringProgram', on_delete=models.PROTECT, related_name='pairs')),
                ('mentor', models.ForeignKey('accounts.Employee', on_delete=models.PROTECT, related_name='mentor_pairs')),
                ('mentee', models.ForeignKey('accounts.Employee', on_delete=models.PROTECT, related_name='mentee_pairs')),
                ('assigned_by', models.ForeignKey('accounts.Employee', on_delete=models.PROTECT, related_name='assigned_pairs')),
                ('status', models.CharField(max_length=24, default='active')),
                ('started_at', models.DateTimeField(auto_now_add=True)),
                ('ended_at', models.DateTimeField(null=True, blank=True)),
                ('end_reason', models.TextField(null=True, blank=True))
            ],
            options={'db_table': 'mentoring_pairs'},
        ),
        migrations.AddConstraint(model_name='mentoringpair', constraint=models.UniqueConstraint(fields=['program', 'mentee'], condition=Q(status='active'), name='one_active_pair_per_program_mentee')),
        migrations.AddConstraint(model_name='mentoringpair', constraint=models.CheckConstraint(condition=~Q(mentor=models.F('mentee')), name='mentor_not_mentee')),
        migrations.CreateModel(
            name='PairStage',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('pair', models.ForeignKey('mentoring.MentoringPair', on_delete=models.PROTECT, related_name='pair_stages')),
                ('stage', models.ForeignKey('mentoring.ProgramStage', on_delete=models.PROTECT)),
                ('status', models.CharField(max_length=24, default='pending')),
                ('completed_at', models.DateTimeField(null=True, blank=True))
            ],
            options={'db_table': 'pair_stages'},
        ),
        migrations.AddConstraint(model_name='pairstage', constraint=models.UniqueConstraint(fields=['pair', 'stage'], name='unique_pair_stage')),
        migrations.CreateModel(
            name='MentoringSession',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('pair', models.ForeignKey('mentoring.MentoringPair', on_delete=models.PROTECT, related_name='sessions')),
                ('planned_at', models.DateTimeField()),
                ('actual_at', models.DateTimeField(null=True, blank=True)),
                ('status', models.CharField(max_length=24, default='planned')),
                ('outcome_summary', models.TextField(null=True, blank=True))
            ],
            options={'db_table': 'mentoring_sessions'},
        ),
        migrations.CreateModel(
            name='MentoringTask',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('pair', models.ForeignKey('mentoring.MentoringPair', on_delete=models.PROTECT, related_name='tasks')),
                ('title', models.CharField(max_length=240)),
                ('description', models.TextField()),
                ('acceptance_criteria', models.TextField(null=True, blank=True)),
                ('due_at', models.DateTimeField(null=True, blank=True)),
                ('status', models.CharField(max_length=24, default='assigned')),
                ('goal', models.ForeignKey('idp.DevelopmentGoal', on_delete=models.PROTECT, null=True, blank=True)),
                ('activity', models.ForeignKey('idp.DevelopmentActivity', on_delete=models.PROTECT, null=True, blank=True))
            ],
            options={'db_table': 'mentoring_tasks'},
        ),
        migrations.CreateModel(
            name='TaskSubmission',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('task', models.ForeignKey('mentoring.MentoringTask', on_delete=models.PROTECT, related_name='submissions')),
                ('attempt_no', models.PositiveIntegerField()),
                ('submitted_by', models.ForeignKey('accounts.Employee', on_delete=models.PROTECT)),
                ('result_text', models.TextField()),
                ('submitted_at', models.DateTimeField(auto_now_add=True))
            ],
            options={'db_table': 'task_submissions'},
        ),
        migrations.AddConstraint(model_name='tasksubmission', constraint=models.UniqueConstraint(fields=['task', 'attempt_no'], name='unique_task_attempt')),
        migrations.CreateModel(
            name='TaskReview',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('submission', models.OneToOneField('mentoring.TaskSubmission', on_delete=models.PROTECT, related_name='review')),
                ('reviewer', models.ForeignKey('accounts.Employee', on_delete=models.PROTECT)),
                ('accepted', models.BooleanField()),
                ('comment', models.TextField(null=True, blank=True)),
                ('reviewed_at', models.DateTimeField(auto_now_add=True))
            ],
            options={'db_table': 'task_reviews'},
        ),
    ]
