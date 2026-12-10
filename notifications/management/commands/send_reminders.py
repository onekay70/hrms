from datetime import date, timedelta

from django.apps import apps
from django.core.management.base import BaseCommand

from hrcommon.utils import hr_users, manager_users, user_for_employee
from notifications.services import notify


class Command(BaseCommand):
    help = "Hantar peringatan harian: dokumen luput dan tarikh akhir penilaian. Jalankan sekali sehari melalui cron."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=30, help="Amaran dokumen luput dalam N hari (lalai 30)")

    def handle(self, *args, **options):
        today = date.today()
        total = self.documents(today, options["days"]) + self.appraisals(today)
        self.stdout.write(self.style.SUCCESS(f"{total} notifikasi dicipta."))

    def documents(self, today, days):
        count = 0
        try:
            models_ = apps.get_app_config("documents").get_models()
        except LookupError:
            self.stdout.write("Aplikasi 'documents' tiada, langkau.")
            return 0
        limit = today + timedelta(days=days)
        for model in models_:
            names = {f.name for f in model._meta.get_fields()}
            if not {"expiry_date", "employee"} <= names:
                continue
            for doc in model.objects.filter(expiry_date__isnull=False, expiry_date__lte=limit).select_related("employee"):
                state = "telah luput" if doc.expiry_date < today else f"akan luput pada {doc.expiry_date:%d/%m/%Y}"
                title = f"Dokumen {state}: {doc.employee.full_name}"
                key = f"doc-{doc.pk}-{doc.expiry_date}-{today.isocalendar()[1]}"
                recipients = list(hr_users()) + [user_for_employee(doc.employee)]
                count += notify(recipients, title, str(doc), "/documents/", kind="document", dedupe_key=key)
        return count

    def appraisals(self, today):
        count = 0
        try:
            Appraisal = apps.get_model("appraisals", "Appraisal")
        except LookupError:
            return 0
        soon = today + timedelta(days=3)
        for a in Appraisal.objects.filter(cycle__status="open").select_related("employee", "cycle"):
            c = a.cycle
            if a.status == "self_review" and c.self_review_deadline and c.self_review_deadline <= soon:
                key = f"appr-self-{a.pk}-{today}"
                count += notify([user_for_employee(a.employee)], f"Tarikh akhir penilaian kendiri: {c.self_review_deadline:%d/%m/%Y}",
                                f"Sila lengkapkan penilaian kendiri untuk {c.name}.", "/appraisals/my/", kind="appraisal", dedupe_key=key)
            if a.status == "manager_review" and c.manager_review_deadline and c.manager_review_deadline <= soon:
                key = f"appr-mgr-{a.pk}-{today}"
                count += notify(manager_users(a.employee), f"Tarikh akhir penilaian manager: {c.manager_review_deadline:%d/%m/%Y}",
                                f"Sila nilai {a.employee.full_name} untuk {c.name}.", "/appraisals/team/", kind="appraisal", dedupe_key=key)
        return count
