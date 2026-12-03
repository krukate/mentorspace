from django.db import migrations


FEEDBACK = (
    ("mentee", "Качество обучения", "Как вы оцениваете поддержку наставника?", "Что в обучении было полезно и что можно улучшить?"),
    ("mentor", "Обратная связь о сотруднике", "Как вы оцениваете выполнение задания сотрудником?", "Что получилось и что сотруднику стоит развить?"),
)


def seed_templates(apps, schema_editor):
    alias = schema_editor.connection.alias
    templates = apps.get_model("surveys", "SurveyTemplate").objects.using(alias)
    questions = apps.get_model("surveys", "SurveyQuestion").objects.using(alias)
    for role, title, rating, opinion in FEEDBACK:
        template = templates.create(feedback_role=role, target_role=role, title=title, purpose=title, is_active=True)
        questions.create(template=template, position=1, question_text=rating, answer_type="scale", scale_min=1, scale_max=5)
        questions.create(template=template, position=2, question_text=opinion, answer_type="text")


class Migration(migrations.Migration):
    dependencies = [("surveys", "0005_surveyassignment_feedback_task_and_more")]
    operations = [migrations.RunPython(seed_templates)]
