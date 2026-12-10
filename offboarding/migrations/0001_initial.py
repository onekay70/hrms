import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

CAT = [("hr", "HR"), ("it", "IT"), ("manager", "Manager"), ("finance", "Kewangan"), ("asset", "Aset"), ("other", "Lain-lain")]
ROLE = [("hr", "HR"), ("it", "IT"), ("manager", "Manager"), ("finance", "Kewangan"), ("employee", "Pekerja")]


def seed(apps, schema_editor):
    T = apps.get_model("offboarding", "OffboardingTaskTemplate")
    items = [
        ("Terima dan rekod surat peletakan jawatan", "hr", "hr", 0),
        ("Serahan tugas dan dokumentasi kerja kepada pengganti", "manager", "manager", 3),
        ("Pulangkan laptop, telefon dan peralatan", "asset", "employee", 1),
        ("Pulangkan kad akses, kunci dan kad pekerja", "asset", "employee", 1),
        ("Tutup akses sistem dan email", "it", "it", 0),
        ("Sesi exit interview", "hr", "hr", 2),
        ("Kira gaji akhir dan baki cuti", "finance", "finance", 3),
        ("Semak pinjaman atau advance yang belum dijelaskan", "finance", "finance", 3),
        ("Keluarkan surat pengesahan perkhidmatan", "hr", "hr", 0),
        ("Kemas kini status pekerja dalam sistem", "hr", "hr", 0),
    ]
    for i, (title, cat, role, days) in enumerate(items):
        T.objects.get_or_create(title=title, defaults={"category": cat, "assigned_role": role, "due_days_before_last_day": days, "order": i})


class Migration(migrations.Migration):
    initial = True
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("core", "0005_bonus_module"),
    ]
    operations = [
        migrations.CreateModel(
            name="OffboardingTaskTemplate",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=200)),
                ("description", models.TextField(blank=True)),
                ("category", models.CharField(choices=CAT, default="other", max_length=20)),
                ("assigned_role", models.CharField(choices=ROLE, default="hr", max_length=20)),
                ("due_days_before_last_day", models.PositiveIntegerField(default=0, help_text="Berapa hari sebelum hari terakhir bekerja.")),
                ("order", models.PositiveIntegerField(default=0)),
                ("active", models.BooleanField(default=True)),
            ],
            options={"ordering": ["order", "id"], "verbose_name": "Templat Tugasan Offboarding", "verbose_name_plural": "Templat Tugasan Offboarding"},
        ),
        migrations.CreateModel(
            name="OffboardingCase",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("reason", models.CharField(choices=[("resignation", "Peletakan Jawatan"), ("contract_end", "Tamat Kontrak"), ("termination", "Penamatan Perkhidmatan"), ("retirement", "Persaraan"), ("other", "Lain-lain")], default="resignation", max_length=20)),
                ("notice_date", models.DateField(help_text="Tarikh notis diterima.")),
                ("last_working_day", models.DateField()),
                ("status", models.CharField(choices=[("in_progress", "Sedang Berjalan"), ("completed", "Selesai"), ("cancelled", "Dibatalkan")], default="in_progress", max_length=20)),
                ("exit_interview_notes", models.TextField(blank=True)),
                ("rehire_eligible", models.BooleanField(default=True)),
                ("notes", models.TextField(blank=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("completed_at", models.DateTimeField(blank=True, null=True)),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL)),
                ("employee", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="offboarding_cases", to="core.employee")),
            ],
            options={"ordering": ["-last_working_day"], "verbose_name": "Offboarding Pekerja", "verbose_name_plural": "Offboarding Pekerja"},
        ),
        migrations.CreateModel(
            name="OffboardingTask",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=200)),
                ("description", models.TextField(blank=True)),
                ("category", models.CharField(choices=CAT, default="other", max_length=20)),
                ("assigned_role", models.CharField(choices=ROLE, default="hr", max_length=20)),
                ("due_date", models.DateField(blank=True, null=True)),
                ("status", models.CharField(choices=[("pending", "Belum Selesai"), ("completed", "Selesai")], default="pending", max_length=20)),
                ("completed_at", models.DateTimeField(blank=True, null=True)),
                ("notes", models.TextField(blank=True)),
                ("order", models.PositiveIntegerField(default=0)),
                ("case", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="tasks", to="offboarding.offboardingcase")),
                ("completed_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["order", "id"]},
        ),
        migrations.RunPython(seed, migrations.RunPython.noop),
    ]
