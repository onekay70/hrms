from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0002_payroll_and_annual_leave"),
    ]

    operations = [
        migrations.AddField(model_name="employee", name="bank_name", field=models.CharField(blank=True, max_length=100)),
        migrations.AddField(model_name="employee", name="bank_account_name", field=models.CharField(blank=True, max_length=150)),
        migrations.AddField(model_name="employee", name="bank_account_no", field=models.CharField(blank=True, max_length=50)),
        migrations.AddField(model_name="payroll", name="pcb_auto", field=models.DecimalField(decimal_places=2, default=0, max_digits=12)),
        migrations.AddField(model_name="payroll", name="pcb_adjustment", field=models.DecimalField(decimal_places=2, default=0, max_digits=12)),
    ]
