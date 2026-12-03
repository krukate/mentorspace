from django.db import migrations, models
import django.db.models.deletion
from django.db.models import Q, F

class Migration(migrations.Migration):
    dependencies = [('surveys','0001_initial')]
    operations = [
        migrations.AddField(model_name='surveytemplate',name='created_by',field=models.ForeignKey(blank=True,null=True,on_delete=django.db.models.deletion.PROTECT,related_name='created_survey_templates',to='accounts.employee')),
        migrations.CreateModel(name='SurveyAssignment',fields=[
            ('id',models.BigAutoField(primary_key=True,serialize=False)),
            ('phase',models.CharField(choices=[('baseline','Первичная'),('followup','Повторная')],max_length=20)),
            ('status',models.CharField(choices=[('pending','Ожидает'),('completed','Завершена'),('cancelled','Отменена')],default='pending',max_length=20)),
            ('due_at',models.DateTimeField(blank=True,null=True)),('created_at',models.DateTimeField(auto_now_add=True)),('completed_at',models.DateTimeField(blank=True,null=True)),
            ('template',models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name='assignments',to='surveys.surveytemplate')),
            ('assigned_by',models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name='assigned_surveys',to='accounts.employee')),
            ('respondent',models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name='survey_assignments',to='accounts.employee')),
            ('program',models.ForeignKey(blank=True,null=True,on_delete=django.db.models.deletion.PROTECT,to='mentoring.mentoringprogram')),
            ('pair',models.ForeignKey(blank=True,null=True,on_delete=django.db.models.deletion.PROTECT,to='mentoring.mentoringpair'))],
            options={'db_table':'survey_assignments','ordering':('-created_at','-pk')}),
        migrations.CreateModel(name='SurveyAccessGrant',fields=[
            ('id',models.BigAutoField(primary_key=True,serialize=False)),
            ('can_view_answers',models.BooleanField(default=True)),('expires_at',models.DateTimeField(blank=True,null=True)),('revoked_at',models.DateTimeField(blank=True,null=True)),('created_at',models.DateTimeField(auto_now_add=True)),
            ('grantee',models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name='survey_access_received',to='accounts.employee')),
            ('respondent',models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name='survey_access_given',to='accounts.employee')),
            ('granted_by',models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name='survey_access_issued',to='accounts.employee')),
            ('program',models.ForeignKey(blank=True,null=True,on_delete=django.db.models.deletion.PROTECT,to='mentoring.mentoringprogram')),
            ('pair',models.ForeignKey(blank=True,null=True,on_delete=django.db.models.deletion.PROTECT,to='mentoring.mentoringpair'))],
            options={'db_table':'survey_access_grants','ordering':('-created_at','-pk')}),
        migrations.AddField(model_name='surveyresponse',name='assignment',field=models.OneToOneField(blank=True,null=True,on_delete=django.db.models.deletion.PROTECT,related_name='submission',to='surveys.surveyassignment')),
        migrations.AddIndex(model_name='surveyassignment', index=models.Index(fields=['respondent','status'],name='survey_assign_inbox_idx')),
        migrations.AddConstraint(model_name='surveyassignment', constraint=models.CheckConstraint(condition=Q(status__in=['pending','completed','cancelled']),name='survey_assignment_status_ck')),
        migrations.AddConstraint(model_name='surveyaccessgrant', constraint=models.CheckConstraint(condition=~Q(grantee=F('respondent')),name='survey_grant_different_people')),
    ]
