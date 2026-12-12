"""Ujian arahan pengurusan cleanup_throttle."""

from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from .models import (
    LoginFailure,
    PasswordResetConfirmAttempt,
    PasswordResetRequest,
)


class CleanupThrottleTests(TestCase):
    def test_padam_rekod_lama(self):
        lama = timezone.now() - timedelta(days=2)
        r1 = LoginFailure.objects.create(username="lama", ip="127.0.0.1")
        r2 = PasswordResetRequest.objects.create(ip="127.0.0.1")
        r3 = PasswordResetConfirmAttempt.objects.create(ip="127.0.0.1")
        LoginFailure.objects.filter(pk=r1.pk).update(created_at=lama)
        PasswordResetRequest.objects.filter(pk=r2.pk).update(created_at=lama)
        PasswordResetConfirmAttempt.objects.filter(pk=r3.pk).update(created_at=lama)
        LoginFailure.objects.create(username="baharu", ip="127.0.0.1")

        out = StringIO()
        call_command("cleanup_throttle", stdout=out)

        self.assertEqual(LoginFailure.objects.count(), 1)
        self.assertEqual(PasswordResetRequest.objects.count(), 0)
        self.assertEqual(PasswordResetConfirmAttempt.objects.count(), 0)
        self.assertIn("3 rekod lama dipadam", out.getvalue())

    def test_pilihan_days_kekalkan_rekod(self):
        tiga_hari = timezone.now() - timedelta(days=3)
        r = LoginFailure.objects.create(username="tiga", ip="127.0.0.1")
        LoginFailure.objects.filter(pk=r.pk).update(created_at=tiga_hari)

        out = StringIO()
        call_command("cleanup_throttle", days=5, stdout=out)

        self.assertEqual(LoginFailure.objects.count(), 1)
        self.assertIn("0 rekod lama dipadam", out.getvalue())
