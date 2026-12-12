from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from core.login_throttle import SIMPAN_HARI
from core.models import LoginFailure, PasswordResetConfirmAttempt, PasswordResetRequest


class Command(BaseCommand):
    help = "Padam rekod cubaan log masuk dan permintaan set semula yang lama. Jalankan sekali sehari melalui cron."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=SIMPAN_HARI, help="Padam rekod lebih lama daripada N hari (lalai 1)")

    def handle(self, *args, **options):
        had = options["days"]
        lama = timezone.now() - timedelta(days=had)
        n1 = LoginFailure.objects.filter(created_at__lt=lama).delete()[0]
        n2 = PasswordResetRequest.objects.filter(created_at__lt=lama).delete()[0]
        n3 = PasswordResetConfirmAttempt.objects.filter(created_at__lt=lama).delete()[0]
        total = n1 + n2 + n3
        self.stdout.write(self.style.SUCCESS(f"{total} rekod lama dipadam (LoginFailure {n1}, PasswordResetRequest {n2}, PasswordResetConfirmAttempt {n3})."))