import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("core", "0005_bonus_module"),
    ]
    operations = [
        migrations.CreateModel(
            name="EmployeeProfile",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("employee", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="ess_profile", to="core.employee")),
                ("user", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="ess_profile", to=settings.AUTH_USER_MODEL)),
            ],
            options={"verbose_name": "Profil ESS", "verbose_name_plural": "Profil ESS"},
        ),
    ]
