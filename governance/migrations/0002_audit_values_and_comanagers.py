import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("governance", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="auditlog",
            name="old_values",
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.AddField(
            model_name="auditlog",
            name="new_values",
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.AlterField(
            model_name="departmentmanager",
            name="department",
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="manager_assignments", to="core.department"),
        ),
        migrations.AlterUniqueTogether(
            name="departmentmanager",
            unique_together={("department", "manager")},
        ),
    ]
