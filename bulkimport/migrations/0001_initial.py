import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = [migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(
            name="ImportJob",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("target", models.CharField(max_length=30)),
                ("filename", models.CharField(max_length=200)),
                ("headers_json", models.TextField()),
                ("rows_json", models.TextField()),
                ("status", models.CharField(choices=[("previewed", "Pratonton"), ("committed", "Selesai")], default="previewed", max_length=20)),
                ("summary", models.CharField(blank=True, max_length=300)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("user", models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="+", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-created_at"], "verbose_name": "Kerja Import", "verbose_name_plural": "Kerja Import"},
        ),
    ]
