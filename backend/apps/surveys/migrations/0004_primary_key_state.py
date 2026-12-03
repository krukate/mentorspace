from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("surveys", "0003_assignment_start_date")]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[],
            state_operations=[
                migrations.AlterField(
                    model_name=name, name="id",
                    field=models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID",
                    ),
                )
                for name in (
                    "surveyaccessgrant", "surveyanswer", "surveyassignment",
                    "surveyquestion", "surveyresponse", "surveytemplate",
                )
            ],
        ),
    ]
