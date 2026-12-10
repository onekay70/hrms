import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def backfill_versions(apps, schema_editor):
    Document = apps.get_model("documents", "EmployeeDocument")
    Version = apps.get_model("documents", "DocumentVersion")
    for doc in Document.objects.all():
        if doc.file and not Version.objects.filter(document=doc, version_number=1).exists():
            Version.objects.create(
                document=doc, version_number=1, file=doc.file,
                issue_date=doc.issue_date, expiry_date=doc.expiry_date,
                notes=doc.notes, uploaded_by=doc.uploaded_by,
            )


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("documents", "0001_initial"),
    ]
    operations = [
        migrations.AddField(model_name="employeedocument", name="version", field=models.PositiveIntegerField(default=1)),
        migrations.AddField(model_name="employeedocument", name="requires_signature", field=models.BooleanField(default=False, help_text="Pekerja perlu menandatangani pengesahan dokumen.")),
        migrations.CreateModel(
            name="DocumentVersion",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("version_number", models.PositiveIntegerField()),
                ("file", models.FileField(upload_to="employee_documents/versions/%Y/%m/")),
                ("issue_date", models.DateField(blank=True, null=True)),
                ("expiry_date", models.DateField(blank=True, null=True)),
                ("notes", models.TextField(blank=True)),
                ("uploaded_at", models.DateTimeField(auto_now_add=True)),
                ("document", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="versions", to="documents.employeedocument")),
                ("uploaded_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-version_number"], "unique_together": {("document", "version_number")}},
        ),
        migrations.CreateModel(
            name="DocumentSignature",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("version_number", models.PositiveIntegerField()),
                ("signed_name", models.CharField(max_length=150)),
                ("signed_at", models.DateTimeField(auto_now_add=True)),
                ("ip_address", models.GenericIPAddressField(blank=True, null=True)),
                ("file_hash", models.CharField(blank=True, max_length=64)),
                ("document", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="signatures", to="documents.employeedocument")),
                ("employee", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="document_signatures", to="core.employee")),
                ("signed_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-signed_at"], "unique_together": {("document", "version_number")}},
        ),
        migrations.CreateModel(
            name="JobDocumentRequirement",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("job_title", models.CharField(max_length=150)),
                ("is_mandatory", models.BooleanField(default=True)),
                ("notes", models.TextField(blank=True)),
                ("category", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="job_requirements", to="documents.documentcategory")),
            ],
            options={"ordering": ["job_title", "category__name"], "unique_together": {("job_title", "category")}, "verbose_name": "Dokumen Wajib Jawatan", "verbose_name_plural": "Dokumen Wajib Jawatan"},
        ),
        migrations.RunPython(backfill_versions, migrations.RunPython.noop),
    ]
