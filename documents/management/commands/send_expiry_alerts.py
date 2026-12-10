from datetime import date, timedelta
from django.contrib.auth.models import User
from django.core.mail import send_mail
from django.core.management.base import BaseCommand
from documents.models import EmployeeDocument


class Command(BaseCommand):
    help = "Hantar emel amaran dokumen yang hampir atau sudah luput"

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=60)

    def handle(self, *args, **options):
        days = options["days"]
        limit = date.today() + timedelta(days=days)
        docs = EmployeeDocument.objects.select_related("employee", "category").filter(expiry_date__lte=limit).order_by("expiry_date")
        if not docs.exists():
            self.stdout.write(self.style.SUCCESS("Tiada dokumen yang hampir luput."))
            return
        lines = []
        for doc in docs:
            state = "LUPUT" if doc.expiry_date < date.today() else "HAMPIR LUPUT"
            lines.append(f"{state}: {doc.employee.full_name} - {doc.title} ({doc.category.name}) - {doc.expiry_date}")
        body = "Amaran dokumen pekerja:\n\n" + "\n".join(lines)
        recipients = list(User.objects.filter(groups__name="HR Admin", email__isnull=False).exclude(email="").values_list("email", flat=True))
        if recipients:
            send_mail("Amaran Dokumen Pekerja", body, None, recipients, fail_silently=False)
            self.stdout.write(self.style.SUCCESS(f"Emel dihantar kepada {len(recipients)} penerima."))
        else:
            self.stdout.write(body)
            self.stdout.write(self.style.WARNING("Tiada emel HR Admin dikonfigurasi. Paparan dicetak di atas."))
