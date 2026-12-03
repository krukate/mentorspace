from django.db import migrations, models
from django.db.models import Q
import django.db.models.deletion


def normalize_task_status(apps, schema_editor):
    Task = apps.get_model('mentoring','MentoringTask')
    Program=apps.get_model('mentoring','MentoringProgram')
    for program in Program.objects.filter(status='planned'):
        program.status='active' if program.pairs.filter(status='active').exists() else 'draft'
        program.save(update_fields=['status'])
    Session=apps.get_model('mentoring','MentoringSession')
    Session.objects.filter(status='planned').update(status='scheduled')
    Task.objects.filter(goal__isnull=False, activity__isnull=False).update(goal=None)
    for old, new in [('submitted','review'), ('returned','revision'), ('accepted','completed')]:
        Task.objects.filter(status=old).update(status=new)


class Migration(migrations.Migration):
    dependencies = [('mentoring','0001_initial'),('idp','0002_idp_operations')]
    operations = [
        migrations.AddField('mentoringprogram','description',models.TextField(blank=True)),
        migrations.AddField('mentoringprogram','objectives',models.TextField(blank=True)),
        migrations.AddField('mentoringprogram','requirements',models.TextField(blank=True)),
        migrations.AddField('mentoringprogram','responsible',models.ForeignKey(to='accounts.employee',null=True,blank=True,on_delete=django.db.models.deletion.PROTECT,related_name='managed_mentoring_programs')),
        migrations.AddField('mentoringprogram','finished_at',models.DateTimeField(null=True,blank=True)),
        migrations.AddField('programstage','description',models.TextField(blank=True)),
        migrations.AddField('mentorprofile','experience',models.TextField(blank=True)),
        migrations.AddField('mentoringsession','topic',models.CharField(max_length=240,blank=True)),
        migrations.AddField('mentoringsession','agenda',models.TextField(blank=True)),
        migrations.AlterField('mentoringsession','status',models.CharField(max_length=24,default='scheduled')),
        migrations.AddField('mentoringsession','format',models.CharField(max_length=24,default='online',choices=[('online','Онлайн'),('offline','Очно'),('hybrid','Смешанный')])),
        migrations.CreateModel('MentoringEvent',fields=[
            ('id',models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name='ID')),
            ('event_type',models.CharField(max_length=48)),
            ('details',models.JSONField(default=dict)),
            ('created_at',models.DateTimeField(auto_now_add=True)),
            ('actor',models.ForeignKey(to='accounts.employee',on_delete=django.db.models.deletion.PROTECT)),
            ('program',models.ForeignKey(to='mentoring.mentoringprogram',null=True,blank=True,on_delete=django.db.models.deletion.PROTECT,related_name='events')),
            ('pair',models.ForeignKey(to='mentoring.mentoringpair',null=True,blank=True,on_delete=django.db.models.deletion.PROTECT,related_name='events')),
        ],options={'db_table':'mentoring_events','ordering':('created_at','pk')}),
        migrations.RunPython(normalize_task_status,migrations.RunPython.noop),
        migrations.AddConstraint('mentoringtask',models.CheckConstraint(condition=Q(goal__isnull=True)|Q(activity__isnull=True),name='mentoring_task_single_idp_link')),
    ]
