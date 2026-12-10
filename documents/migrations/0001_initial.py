import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def default_categories(apps, schema_editor):
    Category = apps.get_model("documents", "DocumentCategory")
    defaults = [
        ("Kontrak Pekerja", True, "Kontrak dan surat tawaran"),
        ("Pasport / Permit", True, "Dokumen imigresen dan permit kerja"),
        ("Medical Check-up", True, "Sijil pemeriksaan kesihatan"),
        ("Sijil Latihan", True, "Sijil kursus dan latihan"),
        ("Polisi Insurans", True, "Polisi insurans pekerja"),
        ("Dokumen Sulit HR", False, "Dokumen dalaman sulit"),
    ]
    for name, expiry, desc in defaults:
        Category.objects.get_or_create(name=name, defaults={"requires_expiry": expiry, "description": desc})


class Migration(migrations.Migration):
    initial = True
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("core", "0005_bonus_module"),
    ]
    operations = [
        migrations.CreateModel(
            name="DocumentCategory",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=100, unique=True)),
                ("description", models.TextField(blank=True)),
                ("requires_expiry", models.BooleanField(default=False)),
                ("active", models.BooleanField(default=True)),
            ],
            options={"ordering": ["name"], "verbose_name": "Kategori Dokumen", "verbose_name_plural": "Kategori Dokumen"},
        ),
        migrations.CreateModel(
            name="EmployeeDocument",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=200)),
                ("file", models.FileField(upload_to="employee_documents/%Y/%m/")),
                ("issue_date", models.DateField(blank=True, null=True)),
                ("expiry_date", models.DateField(blank=True, null=True)),
                ("notes", models.TextField(blank=True)),
                ("is_confidential", models.BooleanField(default=False, help_text="Jika ditanda, hanya HR boleh melihat dokumen ini.")),
                ("uploaded_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("category", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="documents", to="documents.documentcategory")),
                ("employee", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="documents", to="core.employee")),
                ("uploaded_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["expiry_date", "employee__first_name"], "verbose_name": "Dokumen Pekerja", "verbose_name_plural": "Dokumen Pekerja"},
        ),
        migrations.RunPython(default_categories, migrations.RunPython.noop),
    ]
