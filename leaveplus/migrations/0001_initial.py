import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

CAP = [("per_request", "Had setiap permohonan"), ("none", "Tiada had tetap"), ("carry", "Daripada baki bawa hadapan")]
GENDER = [("any", "Semua"), ("female", "Perempuan sahaja"), ("male", "Lelaki sahaja")]
STATUS = [("pending", "Menunggu"), ("approved", "Diluluskan"), ("rejected", "Ditolak"), ("cancelled", "Dibatalkan")]


def seed(apps, schema_editor):
    P = apps.get_model("leaveplus", "LeavePolicy")
    rows = [
        dict(code="maternity", name="Cuti Bersalin", cap_type="per_request", entitlement_days=98, gender="female", paid=True,
             calendar_days=True, requires_document=True,
             note="98 hari berturut-turut termasuk hari rehat dan cuti umum. HR sahkan syarat 90 hari bekerja dalam 9 bulan sebelum bersalin dan kurang 5 anak hidup."),
        dict(code="paternity", name="Cuti Paterniti", cap_type="per_request", entitlement_days=7, gender="male", paid=True,
             calendar_days=True, min_service_months=12, lifetime_limit=5, requires_document=True,
             note="7 hari berturut-turut, untuk lelaki berkahwin, maksimum 5 kelahiran. Pekerja mesti memaklumkan kehamilan isteri 30 hari sebelum jangkaan bersalin."),
        dict(code="unpaid", name="Cuti Tanpa Gaji", cap_type="none", gender="any", paid=False, calendar_days=False,
             note="Dipotong daripada gaji mengikut kadar sehari."),
        dict(code="carry", name="Cuti Tahunan Bawa Hadapan", cap_type="carry", gender="any", paid=True, calendar_days=False,
             note="Menggunakan baki yang dibawa hadapan oleh HR sebelum tarikh luput."),
    ]
    for row in rows:
        P.objects.get_or_create(code=row["code"], defaults=row)


class Migration(migrations.Migration):
    initial = True
    dependencies = [migrations.swappable_dependency(settings.AUTH_USER_MODEL), ("core", "0006_alter_employee_annual_leave_override")]
    operations = [
        migrations.CreateModel(
            name="LeavePolicy",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("code", models.SlugField(unique=True)),
                ("name", models.CharField(max_length=100)),
                ("cap_type", models.CharField(choices=CAP, default="none", max_length=20)),
                ("entitlement_days", models.DecimalField(blank=True, decimal_places=1, max_digits=6, null=True)),
                ("gender", models.CharField(choices=GENDER, default="any", max_length=10)),
                ("paid", models.BooleanField(default=True)),
                ("calendar_days", models.BooleanField(default=False, help_text="Kira hari kalendar termasuk hujung minggu dan cuti umum.")),
                ("min_service_months", models.PositiveIntegerField(default=0)),
                ("lifetime_limit", models.PositiveIntegerField(blank=True, help_text="Bilangan maksimum permohonan sepanjang perkhidmatan.", null=True)),
                ("requires_document", models.BooleanField(default=False)),
                ("note", models.CharField(blank=True, max_length=300)),
                ("active", models.BooleanField(default=True)),
            ],
            options={"ordering": ["name"], "verbose_name": "Polisi Cuti", "verbose_name_plural": "Polisi Cuti"},
        ),
        migrations.CreateModel(
            name="LeaveRequestPlus",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("start_date", models.DateField()),
                ("end_date", models.DateField()),
                ("days", models.DecimalField(decimal_places=1, max_digits=6)),
                ("reason", models.TextField(blank=True)),
                ("attachment", models.FileField(blank=True, upload_to="leaveplus/%Y/%m/")),
                ("status", models.CharField(choices=STATUS, default="pending", max_length=20)),
                ("decided_at", models.DateTimeField(blank=True, null=True)),
                ("decision_note", models.CharField(blank=True, max_length=300)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("decided_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="+", to=settings.AUTH_USER_MODEL)),
                ("employee", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="leaveplus_requests", to="core.employee")),
                ("policy", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="requests", to="leaveplus.leavepolicy")),
            ],
            options={"ordering": ["-created_at"], "verbose_name": "Permohonan Cuti Khas", "verbose_name_plural": "Permohonan Cuti Khas"},
        ),
        migrations.CreateModel(
            name="CarryForward",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("from_year", models.PositiveIntegerField()),
                ("days", models.DecimalField(decimal_places=1, max_digits=5)),
                ("expires_on", models.DateField()),
                ("note", models.CharField(blank=True, max_length=200)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="+", to=settings.AUTH_USER_MODEL)),
                ("employee", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="carry_forwards", to="core.employee")),
            ],
            options={"ordering": ["-from_year"], "unique_together": {("employee", "from_year")}, "verbose_name": "Cuti Bawa Hadapan", "verbose_name_plural": "Cuti Bawa Hadapan"},
        ),
        migrations.RunPython(seed, migrations.RunPython.noop),
    ]
