from django.db import migrations, models

from apps.mentoring.models import generate_program_code


def populate_codes(apps, schema_editor):
    programs = apps.get_model("mentoring", "MentoringProgram").objects.using(schema_editor.connection.alias)
    for program in programs.all().iterator():
        program.code = f"MP-{program.pk}"
        program.save(update_fields=["code"])


class Migration(migrations.Migration):
    dependencies = [("mentoring", "0002_stage05_workflows")]

    operations = [
        migrations.AddField("mentoringprogram", "code", models.CharField(max_length=40, null=True)),
        migrations.RunPython(populate_codes, migrations.RunPython.noop),
        migrations.AlterField(
            "mentoringprogram", "code",
            models.CharField(max_length=40, unique=True, default=generate_program_code),
        ),
    ]
