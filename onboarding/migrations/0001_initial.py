import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def seed_template(apps, schema_editor):
    Template = apps.get_model("onboarding", "OnboardingTemplate")
    Task = apps.get_model("onboarding", "OnboardingTaskTemplate")
    template, _ = Template.objects.get_or_create(name="Default Onboarding", defaults={"description": "Senarai semak standard pekerja baru."})
    tasks = [
        ("Serah dan tandatangan kontrak", "document", "hr", 0),
        ("Daftar maklumat bank dan payroll", "hr", "employee", 0),
        ("Sediakan email dan akses sistem", "it", "it", 0),
        ("Sediakan laptop dan peralatan kerja", "it", "it", 0),
        ("Sesi orientasi HR dan polisi company", "hr", "hr", 1),
        ("Baca handbook pekerja", "document", "employee", 1),
        ("Sesi 1-on-1 dengan manager", "manager", "manager", 2),
        ("Tetapkan KPI 90 hari pertama", "manager", "manager", 3),
        ("Daftar program latihan wajib", "training", "hr", 5),
    ]
    for i, (title, category, role, days) in enumerate(tasks):
        Task.objects.get_or_create(template=template, title=title, defaults={"category": category, "assigned_role": role, "due_days": days, "order": i})


class Migration(migrations.Migration):
    initial = True
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("core", "0005_bonus_module"),
    ]
    operations = [
        migrations.CreateModel(
            name="OnboardingTemplate",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=150)),
                ("job_title", models.CharField(blank=True, max_length=150)),
                ("description", models.TextField(blank=True)),
                ("active", models.BooleanField(default=True)),
                ("department", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to="core.department")),
            ],
            options={"ordering": ["name"], "verbose_name": "Templat Onboarding", "verbose_name_plural": "Templat Onboarding"},
        ),
        migrations.CreateModel(
            name="OnboardingTaskTemplate",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=200)),
                ("description", models.TextField(blank=True)),
                ("category", models.CharField(choices=[("hr", "HR"), ("it", "IT"), ("manager", "Manager"), ("document", "Dokumen"), ("training", "Latihan"), ("other", "Lain-lain")], default="other", max_length=20)),
                ("assigned_role", models.CharField(choices=[("hr", "HR"), ("it", "IT"), ("manager", "Manager"), ("employee", "Pekerja")], default="hr", max_length=20)),
                ("due_days", models.PositiveIntegerField(default=0, help_text="Jumlah hari selepas tarikh mula.")),
                ("order", models.PositiveIntegerField(default=0)),
                ("template", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="tasks", to="onboarding.onboardingtemplate")),
            ],
            options={"ordering": ["order", "id"]},
        ),
        migrations.CreateModel(
            name="OnboardingCase",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("start_date", models.DateField()),
                ("target_completion_date", models.DateField(blank=True, null=True)),
                ("status", models.CharField(choices=[("in_progress", "Sedang Berjalan"), ("completed", "Selesai"), ("cancelled", "Dibatalkan")], default="in_progress", max_length=20)),
                ("notes", models.TextField(blank=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("completed_at", models.DateTimeField(blank=True, null=True)),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL)),
                ("employee", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="onboarding_cases", to="core.employee")),
                ("template", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to="onboarding.onboardingtemplate")),
            ],
            options={"ordering": ["-start_date"], "verbose_name": "Onboarding Pekerja", "verbose_name_plural": "Onboarding Pekerja"},
        ),
        migrations.CreateModel(
            name="OnboardingTask",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=200)),
                ("description", models.TextField(blank=True)),
                ("category", models.CharField(choices=[("hr", "HR"), ("it", "IT"), ("manager", "Manager"), ("document", "Dokumen"), ("training", "Latihan"), ("other", "Lain-lain")], default="other", max_length=20)),
                ("assigned_role", models.CharField(choices=[("hr", "HR"), ("it", "IT"), ("manager", "Manager"), ("employee", "Pekerja")], default="hr", max_length=20)),
                ("due_date", models.DateField(blank=True, null=True)),
                ("status", models.CharField(choices=[("pending", "Belum Selesai"), ("completed", "Selesai")], default="pending", max_length=20)),
                ("completed_at", models.DateTimeField(blank=True, null=True)),
                ("notes", models.TextField(blank=True)),
                ("order", models.PositiveIntegerField(default=0)),
                ("case", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="tasks", to="onboarding.onboardingcase")),
                ("completed_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["order", "id"]},
        ),
        migrations.RunPython(seed_template, migrations.RunPython.noop),
    ]
