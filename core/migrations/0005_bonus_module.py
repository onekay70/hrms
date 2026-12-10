import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0004_claim_module"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Bonus",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("category", models.CharField(choices=[("bonus", "Bonus"), ("incentive", "Insentif")], default="bonus", max_length=20)),
                ("bonus_type", models.CharField(choices=[("annual", "Bonus Tahunan"), ("performance", "Bonus Prestasi"), ("sales", "Insentif Jualan"), ("attendance", "Insentif Kehadiran"), ("referral", "Insentif Rujukan"), ("retention", "Bonus Kekal Khidmat"), ("adhoc", "Bonus Ad-hoc")], max_length=30)),
                ("title", models.CharField(max_length=150)),
                ("period", models.DateField(help_text="Bulan bonus atau insentif dibayar.")),
                ("amount", models.DecimalField(decimal_places=2, max_digits=12)),
                ("description", models.TextField(blank=True)),
                ("status", models.CharField(choices=[("pending", "Menunggu"), ("approved", "Diluluskan"), ("rejected", "Ditolak"), ("paid", "Dibayar")], default="pending", max_length=20)),
                ("submitted_at", models.DateTimeField(auto_now_add=True)),
                ("reviewed_at", models.DateTimeField(blank=True, null=True)),
                ("employee", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="bonuses", to="core.employee")),
                ("payroll", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="bonuses", to="core.payroll")),
                ("reviewed_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-period", "employee__first_name"]},
        ),
    ]
