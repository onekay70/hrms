import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

LEVELS = [("hr", "Tahap HR"), ("manager", "Tahap Manager"), ("employee", "Tahap Pekerja")]
ACCESS = [("view", "Lihat"), ("manage", "Urus")]


def seed(apps, schema_editor):
    from rbac.registry import DEFAULT_ROLES, BASE_GROUPS
    Role = apps.get_model("rbac", "Role")
    RolePermission = apps.get_model("rbac", "RolePermission")
    Group = apps.get_model("auth", "Group")
    for name in BASE_GROUPS.values():
        Group.objects.get_or_create(name=name)
    for spec in DEFAULT_ROLES:
        role, created = Role.objects.get_or_create(name=spec["name"], defaults={
            "description": spec["description"], "base_level": spec["level"], "is_system": spec["system"]})
        if created:
            for module, access in spec["perms"].items():
                RolePermission.objects.create(role=role, module=module, access=access)


class Migration(migrations.Migration):
    initial = True
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("auth", "0001_initial"),
    ]
    operations = [
        migrations.CreateModel(
            name="Role",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=100, unique=True)),
                ("description", models.CharField(blank=True, max_length=255)),
                ("base_level", models.CharField(choices=LEVELS, default="employee", max_length=20)),
                ("is_system", models.BooleanField(default=False)),
                ("is_active", models.BooleanField(default=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={"ordering": ["-is_system", "name"], "verbose_name": "Peranan", "verbose_name_plural": "Peranan"},
        ),
        migrations.CreateModel(
            name="RolePermission",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("module", models.CharField(max_length=50)),
                ("access", models.CharField(choices=ACCESS, max_length=10)),
                ("role", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="permissions", to="rbac.role")),
            ],
            options={"unique_together": {("role", "module")}, "verbose_name": "Kebenaran Peranan", "verbose_name_plural": "Kebenaran Peranan"},
        ),
        migrations.CreateModel(
            name="UserRole",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("assigned_at", models.DateTimeField(auto_now=True)),
                ("role", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="assignments", to="rbac.role")),
                ("user", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="rbac_role", to=settings.AUTH_USER_MODEL)),
            ],
            options={"verbose_name": "Peranan Pengguna", "verbose_name_plural": "Peranan Pengguna"},
        ),
        migrations.RunPython(seed, migrations.RunPython.noop),
    ]
