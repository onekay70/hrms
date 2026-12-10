from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand

ROLES = ["HR Admin", "Manager", "Employee"]


class Command(BaseCommand):
    help = "Cipta kumpulan peranan HR Admin, Manager dan Employee"

    def handle(self, *args, **options):
        for name in ROLES:
            group, created = Group.objects.get_or_create(name=name)
            state = "dicipta" if created else "sudah wujud"
            self.stdout.write(f"{name}: {state}")
        self.stdout.write(self.style.SUCCESS("Peranan sedia digunakan."))
