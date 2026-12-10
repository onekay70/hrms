import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = [migrations.swappable_dependency(settings.AUTH_USER_MODEL), ("core", "0006_alter_employee_annual_leave_override")]
    operations = [
        migrations.CreateModel(
            name="PayslipEmailLog",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("to_email", models.CharField(blank=True, max_length=200)),
                ("success", models.BooleanField(default=False)),
                ("error", models.CharField(blank=True, max_length=300)),
                ("sent_at", models.DateTimeField(auto_now_add=True)),
                ("payroll", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="+", to="core.payroll")),
                ("sent_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="+", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-sent_at"], "verbose_name": "Log Emel Slip Gaji", "verbose_name_plural": "Log Emel Slip Gaji"},
        ),
    ]
