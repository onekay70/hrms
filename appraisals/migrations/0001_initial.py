import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

CAT = [("kpi", "KPI"), ("competency", "Kompetensi"), ("values", "Nilai Company")]
ST = [("self_review", "Penilaian Kendiri"), ("manager_review", "Penilaian Manager"), ("hr_review", "Semakan HR"), ("completed", "Selesai")]
REC = [("none", "Tiada"), ("increment", "Cadangan Increment"), ("bonus", "Cadangan Bonus"), ("promotion", "Cadangan Kenaikan Pangkat"), ("training", "Perlu Latihan"), ("pip", "Pelan Penambahbaikan Prestasi")]


def seed(apps, schema_editor):
    C = apps.get_model("appraisals", "AppraisalCriterion")
    items = [
        ("Pencapaian Sasaran Kerja (KPI)", "kpi", 30, "Sejauh mana sasaran kerja dicapai."),
        ("Kualiti Kerja", "kpi", 15, "Ketepatan, kemas dan kebolehpercayaan hasil kerja."),
        ("Kemahiran Teknikal / Fungsi", "competency", 15, "Kemahiran yang diperlukan untuk jawatan."),
        ("Komunikasi dan Kerjasama", "competency", 15, "Komunikasi dan kerja berpasukan."),
        ("Inisiatif dan Penyelesaian Masalah", "competency", 15, "Berinisiatif dan menyelesaikan masalah."),
        ("Kehadiran dan Disiplin", "values", 10, "Ketepatan masa dan pematuhan polisi."),
    ]
    for i, (name, cat, weight, desc) in enumerate(items):
        C.objects.get_or_create(name=name, defaults={"category": cat, "weight": weight, "description": desc, "order": i})


class Migration(migrations.Migration):
    initial = True
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("core", "0005_bonus_module"),
    ]
    operations = [
        migrations.CreateModel(
            name="AppraisalCriterion",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=200)),
                ("description", models.TextField(blank=True)),
                ("category", models.CharField(choices=CAT, default="competency", max_length=20)),
                ("weight", models.DecimalField(decimal_places=2, default=10, max_digits=5)),
                ("order", models.PositiveIntegerField(default=0)),
                ("active", models.BooleanField(default=True)),
            ],
            options={"ordering": ["order", "id"], "verbose_name": "Kriteria Penilaian", "verbose_name_plural": "Kriteria Penilaian"},
        ),
        migrations.CreateModel(
            name="AppraisalCycle",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=150)),
                ("start_date", models.DateField()),
                ("end_date", models.DateField()),
                ("self_review_deadline", models.DateField(blank=True, null=True)),
                ("manager_review_deadline", models.DateField(blank=True, null=True)),
                ("status", models.CharField(choices=[("draft", "Draf"), ("open", "Dibuka"), ("closed", "Ditutup")], default="draft", max_length=20)),
                ("description", models.TextField(blank=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={"ordering": ["-start_date"], "verbose_name": "Kitaran Penilaian", "verbose_name_plural": "Kitaran Penilaian"},
        ),
        migrations.CreateModel(
            name="Appraisal",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("status", models.CharField(choices=ST, default="self_review", max_length=20)),
                ("self_comment", models.TextField(blank=True)),
                ("manager_comment", models.TextField(blank=True)),
                ("hr_comment", models.TextField(blank=True)),
                ("overall_score", models.DecimalField(blank=True, decimal_places=2, max_digits=4, null=True)),
                ("rating", models.CharField(blank=True, max_length=50)),
                ("recommendation", models.CharField(choices=REC, default="none", max_length=20)),
                ("self_submitted_at", models.DateTimeField(blank=True, null=True)),
                ("manager_submitted_at", models.DateTimeField(blank=True, null=True)),
                ("completed_at", models.DateTimeField(blank=True, null=True)),
                ("acknowledged_at", models.DateTimeField(blank=True, null=True)),
                ("cycle", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="appraisals", to="appraisals.appraisalcycle")),
                ("employee", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="appraisals", to="core.employee")),
                ("manager_reviewer", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="+", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["cycle", "employee__first_name"], "unique_together": {("cycle", "employee")}, "verbose_name": "Penilaian Prestasi", "verbose_name_plural": "Penilaian Prestasi"},
        ),
        migrations.CreateModel(
            name="AppraisalScore",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("criterion_name", models.CharField(max_length=200)),
                ("description", models.TextField(blank=True)),
                ("category", models.CharField(choices=CAT, default="competency", max_length=20)),
                ("weight", models.DecimalField(decimal_places=2, default=10, max_digits=5)),
                ("self_score", models.PositiveSmallIntegerField(blank=True, null=True)),
                ("manager_score", models.PositiveSmallIntegerField(blank=True, null=True)),
                ("self_comment", models.TextField(blank=True)),
                ("manager_comment", models.TextField(blank=True)),
                ("order", models.PositiveIntegerField(default=0)),
                ("appraisal", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="scores", to="appraisals.appraisal")),
            ],
            options={"ordering": ["order", "id"]},
        ),
        migrations.RunPython(seed, migrations.RunPython.noop),
    ]
