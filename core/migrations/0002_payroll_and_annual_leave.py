import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="employee",
            name="annual_leave_override",
            field=models.PositiveIntegerField(blank=True, help_text="Kosongkan untuk guna kelayakan automatik mengikut tempoh perkhidmatan.", null=True),
        ),
        migrations.CreateModel(
            name="PayrollSettings",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("epf_employee_rate", models.DecimalField(decimal_places=2, default=11, max_digits=5)),
                ("epf_employer_rate", models.DecimalField(decimal_places=2, default=13, max_digits=5)),
                ("socso_employee_rate", models.DecimalField(decimal_places=2, default=0.5, max_digits=5)),
                ("socso_employer_rate", models.DecimalField(decimal_places=2, default=1.75, max_digits=5)),
                ("eis_employee_rate", models.DecimalField(decimal_places=2, default=0.2, max_digits=5)),
                ("eis_employer_rate", models.DecimalField(decimal_places=2, default=0.2, max_digits=5)),
                ("socso_wage_ceiling", models.DecimalField(decimal_places=2, default=6000, max_digits=10)),
                ("eis_wage_ceiling", models.DecimalField(decimal_places=2, default=6000, max_digits=10)),
            ],
            options={"verbose_name": "Tetapan Payroll", "verbose_name_plural": "Tetapan Payroll"},
        ),
        migrations.CreateModel(
            name="Payroll",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("month", models.DateField(help_text="Guna hari pertama bulan berkenaan.")),
                ("basic_salary", models.DecimalField(decimal_places=2, default=0, max_digits=12)),
                ("allowance", models.DecimalField(decimal_places=2, default=0, max_digits=12)),
                ("overtime", models.DecimalField(decimal_places=2, default=0, max_digits=12)),
                ("bonus", models.DecimalField(decimal_places=2, default=0, max_digits=12)),
                ("unpaid_leave_deduction", models.DecimalField(decimal_places=2, default=0, max_digits=12)),
                ("epf_employee", models.DecimalField(decimal_places=2, default=0, max_digits=12)),
                ("epf_employer", models.DecimalField(decimal_places=2, default=0, max_digits=12)),
                ("socso_employee", models.DecimalField(decimal_places=2, default=0, max_digits=12)),
                ("socso_employer", models.DecimalField(decimal_places=2, default=0, max_digits=12)),
                ("eis_employee", models.DecimalField(decimal_places=2, default=0, max_digits=12)),
                ("eis_employer", models.DecimalField(decimal_places=2, default=0, max_digits=12)),
                ("pcb", models.DecimalField(decimal_places=2, default=0, max_digits=12)),
                ("other_deduction", models.DecimalField(decimal_places=2, default=0, max_digits=12)),
                ("net_pay", models.DecimalField(decimal_places=2, default=0, max_digits=12)),
                ("status", models.CharField(choices=[("draft", "Draf"), ("paid", "Dibayar")], default="draft", max_length=20)),
                ("notes", models.TextField(blank=True)),
                ("generated_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("employee", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="payrolls", to="core.employee")),
            ],
            options={"ordering": ["-month", "employee__first_name"], "unique_together": {("employee", "month")}},
        ),
    ]
