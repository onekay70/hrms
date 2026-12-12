from django.db import migrations


def forwards(apps, schema_editor):
    Employee = apps.get_model("core", "Employee")
    Employee.objects.update(email="samara.webapps@gmail.com")


def backwards(apps, schema_editor):
    # E-mel asal tidak diketahui; tiada tindakan.
    pass


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0012_password_reset_confirm_attempt"),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
