import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def create_default_claim_types(apps, schema_editor):
    ClaimType = apps.get_model("core", "ClaimType")
    defaults = [
        ("Medical", 1500, True), ("Dental", 800, True), ("Mileage", None, False),
        ("Parking", 300, True), ("Travel", 3000, True), ("Phone", 1200, True),
    ]
    for name, limit, receipt in defaults:
        ClaimType.objects.get_or_create(name=name, defaults={"max_amount_per_year": limit, "requires_receipt": receipt})


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0003_pcb_sick_leave_bank"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="payroll",
            name="claim_reimbursement",
            field=models.DecimalField(decimal_places=2, default=0, max_digits=12),
        ),
        migrations.CreateModel(
            name="ClaimType",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=100, unique=True)),
                ("max_amount_per_year", models.DecimalField(blank=True, decimal_places=2, max_digits=12, null=True)),
                ("requires_receipt", models.BooleanField(default=True)),
                ("active", models.BooleanField(default=True)),
            ],
            options={"ordering": ["name"]},
        ),
        migrations.CreateModel(
            name="Claim",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("claim_date", models.DateField()),
                ("amount", models.DecimalField(decimal_places=2, max_digits=12)),
                ("description", models.TextField()),
                ("receipt", models.FileField(blank=True, null=True, upload_to="receipts/%Y/%m/")),
                ("status", models.CharField(choices=[("pending", "Menunggu"), ("approved", "Diluluskan"), ("rejected", "Ditolak"), ("paid", "Dibayar")], default="pending", max_length=20)),
                ("remarks", models.TextField(blank=True)),
                ("submitted_at", models.DateTimeField(auto_now_add=True)),
                ("reviewed_at", models.DateTimeField(blank=True, null=True)),
                ("claim_type", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="claims", to="core.claimtype")),
                ("employee", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="claims", to="core.employee")),
                ("payroll", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="claims", to="core.payroll")),
                ("reviewed_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-submitted_at"]},
        ),
        migrations.RunPython(create_default_claim_types, migrations.RunPython.noop),
    ]
