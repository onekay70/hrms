import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = [("core", "0006_alter_employee_annual_leave_override")]
    operations = [
        migrations.CreateModel(
            name="CompanyStatutory",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("company_name", models.CharField(blank=True, max_length=200)),
                ("perkeso_employer_code", models.CharField(blank=True, max_length=12, verbose_name="Kod Majikan PERKESO")),
                ("mycoid_ssm", models.CharField(blank=True, max_length=20, verbose_name="No. MyCoID/SSM")),
                ("epf_employer_no", models.CharField(blank=True, max_length=20, verbose_name="No. Majikan KWSP")),
                ("lhdn_employer_no", models.CharField(blank=True, max_length=20, verbose_name="No. Majikan LHDN (E)")),
                ("lhdn_hq_no", models.CharField(blank=True, help_text="Kosongkan jika sama dengan No. Majikan.", max_length=20, verbose_name="No. Majikan LHDN Ibu Pejabat")),
                ("bank_format", models.CharField(default="generic", max_length=20)),
            ],
            options={"verbose_name": "Maklumat Statutori Syarikat", "verbose_name_plural": "Maklumat Statutori Syarikat"},
        ),
        migrations.CreateModel(
            name="EmployeeStatutory",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("ic_no", models.CharField(blank=True, max_length=20, verbose_name="No. KP (baharu)")),
                ("passport_no", models.CharField(blank=True, max_length=12, verbose_name="No. Pasport")),
                ("country_code", models.CharField(blank=True, max_length=2, verbose_name="Kod Negara (2 huruf)")),
                ("is_foreign", models.BooleanField(default=False, verbose_name="Pekerja asing")),
                ("socso_foreign_no", models.CharField(blank=True, max_length=12, verbose_name="No. SSFW/SSFDW PERKESO")),
                ("epf_member_no", models.CharField(blank=True, max_length=20, verbose_name="No. Ahli KWSP")),
                ("tax_ref_no", models.CharField(blank=True, max_length=20, verbose_name="No. Rujukan Cukai")),
                ("tax_wife_code", models.CharField(default="0", max_length=1, verbose_name="Kod isteri (0-9)")),
                ("bank_name", models.CharField(blank=True, max_length=60, verbose_name="Bank")),
                ("bank_account_no", models.CharField(blank=True, max_length=30, verbose_name="No. Akaun Bank")),
                ("employee", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="statutory", to="core.employee")),
            ],
            options={"verbose_name": "Maklumat Statutori Pekerja", "verbose_name_plural": "Maklumat Statutori Pekerja"},
        ),
    ]
