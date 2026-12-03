from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone
import django.db.models.functions.text

class Migration(migrations.Migration):
    dependencies = [("accounts", "0001_initial"), ("organization", "0001_initial")]
    operations = [
        migrations.AlterField(model_name="user", name="date_joined", field=models.DateTimeField(db_column="created_at", default=django.utils.timezone.now, verbose_name="date joined")),
        migrations.AddConstraint(model_name="user", constraint=models.UniqueConstraint(django.db.models.functions.text.Lower("email"), name="users_email_case_insensitive_unique")),
        migrations.CreateModel(name="Employee", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("full_name", models.CharField(max_length=200)),
            ("user", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name="employee", to=settings.AUTH_USER_MODEL)),
            ("department", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="employees", to="organization.department")),
            ("position", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="employees", to="organization.position")),
            ("manager", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="reports", to="accounts.employee")),
        ], options={"db_table": "employees"}),
        migrations.CreateModel(name="LoginAttempt", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("key", models.CharField(max_length=64, unique=True)),
            ("failures", models.PositiveSmallIntegerField(default=0)),
            ("window_started", models.DateTimeField()),
        ], options={"db_table": "auth_login_attempts"}),
    ]
