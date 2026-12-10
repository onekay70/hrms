import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("core", "0005_bonus_module"),
    ]
    operations = [
        migrations.CreateModel(
            name="DepartmentManager",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("department", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="manager_assignment", to="core.department")),
                ("manager", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="managed_departments", to=settings.AUTH_USER_MODEL)),
            ],
            options={"verbose_name": "Manager Jabatan", "verbose_name_plural": "Manager Jabatan"},
        ),
        migrations.CreateModel(
            name="AuditLog",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("action", models.CharField(choices=[("create", "Cipta"), ("update", "Kemaskini"), ("delete", "Padam")], max_length=20)),
                ("model_name", models.CharField(max_length=100)),
                ("object_id", models.CharField(blank=True, max_length=100)),
                ("description", models.TextField(blank=True)),
                ("ip_address", models.GenericIPAddressField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("user", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-created_at"], "verbose_name": "Audit Log", "verbose_name_plural": "Audit Log"},
        ),
    ]
