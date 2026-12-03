from django.db import migrations, models
import django.db.models.deletion
import django.core.validators
from django.db.models import Q, F


class Migration(migrations.Migration):
    initial = True
    dependencies = [('accounts','0003_alter_user_options'),('mentoring','0002_stage05_workflows')]
    operations = [
        migrations.CreateModel(name='SurveyTemplate', fields=[
            ('id',models.BigAutoField(primary_key=True,serialize=False)),
            ('title',models.CharField(max_length=240)),
            ('target_role',models.CharField(max_length=40,choices=[('employee','Сотрудник'),('mentor','Наставник'),('mentee','Наставляемый'),('all','Все участники')])),
            ('purpose',models.TextField()),('is_active',models.BooleanField(default=False)),
        ],options={'db_table':'survey_templates','ordering':('-id',)}),
        migrations.CreateModel(name='SurveyQuestion',fields=[
            ('id',models.BigAutoField(primary_key=True,serialize=False)),('position',models.PositiveIntegerField(validators=[django.core.validators.MinValueValidator(1)])),
            ('question_text',models.TextField()),('answer_type',models.CharField(max_length=24,choices=[('scale','Шкала'),('numeric','Число'),('text','Текст')])),
            ('scale_min',models.SmallIntegerField(blank=True,null=True)),('scale_max',models.SmallIntegerField(blank=True,null=True)),
            ('template',models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name='questions',to='surveys.surveytemplate')),
        ], options={'db_table':'survey_questions','ordering':('position','pk')}),
        migrations.CreateModel(name='SurveyResponse',fields=[
            ('id',models.BigAutoField(primary_key=True,serialize=False)),
            ('phase',models.CharField(max_length=20,choices=[('baseline','Первичная'),('followup','Повторная')],default='baseline')),
            ('submitted_at',models.DateTimeField(auto_now_add=True)),
            ('template',models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name='responses',to='surveys.surveytemplate')),
            ('respondent',models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name='survey_responses',to='accounts.employee')),
            ('program',models.ForeignKey(blank=True,null=True,on_delete=django.db.models.deletion.PROTECT,to='mentoring.mentoringprogram')),
            ('pair',models.ForeignKey(blank=True,null=True,on_delete=django.db.models.deletion.PROTECT,to='mentoring.mentoringpair')),
        ],options={'db_table':'survey_responses','ordering':('-submitted_at','-pk')}),
        migrations.CreateModel(name='SurveyAnswer',fields=[
            ('id',models.BigAutoField(primary_key=True,serialize=False)),
            ('numeric_answer',models.DecimalField(blank=True,decimal_places=2,max_digits=8,null=True)),
            ('text_answer',models.TextField(blank=True,null=True)),
            ('response',models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name='answers',to='surveys.surveyresponse')),
            ('question',models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to='surveys.surveyquestion')),
        ],options={'db_table':'survey_answers'}),
        migrations.AddConstraint(model_name='surveyquestion',constraint=models.UniqueConstraint(fields=('template','position'),name='survey_unique_question_position')),
        migrations.AddConstraint(model_name='surveyquestion',constraint=models.CheckConstraint(condition=Q(position__gte=1),name='survey_question_positive_position')),
        migrations.AddConstraint(model_name='surveyquestion',constraint=models.CheckConstraint(condition=Q(answer_type='scale',scale_min__isnull=False,scale_max__isnull=False,scale_max__gte=F('scale_min'))|Q(answer_type__in=['text','numeric'],scale_min__isnull=True,scale_max__isnull=True),name='survey_question_scale_bounds')),
        migrations.AddConstraint(model_name='surveyanswer',constraint=models.UniqueConstraint(fields=('response','question'),name='survey_unique_response_question')),
        migrations.AddConstraint(model_name='surveyanswer',constraint=models.CheckConstraint(condition=Q(numeric_answer__isnull=False,text_answer__isnull=True)|Q(numeric_answer__isnull=True,text_answer__isnull=False),name='survey_answer_value_xor')),
        migrations.AddIndex(model_name='surveyresponse',index=models.Index(fields=('respondent','phase','-submitted_at'),name='survey_respondent_phase_idx')),
    ]
