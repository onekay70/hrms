"""Ujian had cubaan pada borang kata laluan baharu.

Rekod cubaan hanya dibuat apabila borang sah (kata laluan diterima).
Had dikira bagi setiap IP dalam tempoh tetap.
"""

import re
from datetime import timedelta

from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .login_throttle import HAD_CONFIRM, TETAPAN_MINIT
from .models import PasswordResetConfirmAttempt

PASSWORD_BAHARU = "KataLaluanBaharu2026!"


class PasswordResetConfirmThrottleTests(TestCase):
    def setUp(self):
        self.pengguna = User.objects.create_user(
            username="pengguna-sahkan",
            password="kata-laluan-lama",
            email="sahkan@contoh.my",
        )

    def _minta_dan_buka(self):
        """Minta pautan set semula dan buka borang. Pulangkan URL borang."""
        self.client.post(reverse("password_reset"), {"email": "sahkan@contoh.my"})
        path = re.search(r"/set-semula/\S+", mail.outbox[-1].body).group(0)
        halaman = self.client.get(path, follow=True)
        self.assertEqual(halaman.status_code, 200)
        return halaman.request["PATH_INFO"]

    def test_rekod_hanya_borang_sah(self):
        url = self._minta_dan_buka()
        sebelum = PasswordResetConfirmAttempt.objects.count()
        # Borang tidak sah: kata laluan tidak sepadan, tidak direkod.
        self.client.post(url, {"new_password1": "x", "new_password2": "y"})
        self.assertEqual(PasswordResetConfirmAttempt.objects.count(), sebelum)
        # Borang sah: direkod.
        response = self.client.post(
            url, {"new_password1": PASSWORD_BAHARU, "new_password2": PASSWORD_BAHARU}
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(PasswordResetConfirmAttempt.objects.count(), sebelum + 1)

    def test_sekat_selepas_had_cubaan(self):
        for _ in range(HAD_CONFIRM):
            PasswordResetConfirmAttempt.objects.create(ip="127.0.0.1")
        url = self._minta_dan_buka()
        response = self.client.post(
            url, {"new_password1": PASSWORD_BAHARU, "new_password2": PASSWORD_BAHARU}
        )
        self.assertEqual(response.status_code, 429)
        self.assertContains(response, "Terlalu banyak cubaan", status_code=429)

    def test_ip_lain_tidak_terkesan(self):
        for _ in range(HAD_CONFIRM):
            PasswordResetConfirmAttempt.objects.create(ip="127.0.0.1")
        url = self._minta_dan_buka()
        response = self.client.post(
            url,
            {"new_password1": PASSWORD_BAHARU, "new_password2": PASSWORD_BAHARU},
            REMOTE_ADDR="10.0.0.9",
        )
        self.assertNotEqual(response.status_code, 429)

    def test_cubaan_lama_tidak_menyekat(self):
        for _ in range(HAD_CONFIRM):
            r = PasswordResetConfirmAttempt.objects.create(ip="127.0.0.1")
            PasswordResetConfirmAttempt.objects.filter(pk=r.pk).update(
                created_at=timezone.now() - timedelta(minutes=TETAPAN_MINIT + 1)
            )
        url = self._minta_dan_buka()
        response = self.client.post(
            url, {"new_password1": PASSWORD_BAHARU, "new_password2": PASSWORD_BAHARU}
        )
        self.assertNotEqual(response.status_code, 429)

    def test_header_proksi_diabaikan_secara_lalai(self):
        for _ in range(HAD_CONFIRM):
            PasswordResetConfirmAttempt.objects.create(ip="127.0.0.1")
        url = self._minta_dan_buka()
        response = self.client.post(
            url,
            {"new_password1": PASSWORD_BAHARU, "new_password2": PASSWORD_BAHARU},
            HTTP_X_FORWARDED_FOR="203.0.113.1",
        )
        self.assertEqual(response.status_code, 429)

    @override_settings(TRUST_X_FORWARDED_FOR=True)
    def test_ip_proksi_dipakai_bila_dipercayai(self):
        for _ in range(HAD_CONFIRM):
            PasswordResetConfirmAttempt.objects.create(ip="203.0.113.7")
        url = self._minta_dan_buka()
        sesak = self.client.post(
            url,
            {"new_password1": PASSWORD_BAHARU, "new_password2": PASSWORD_BAHARU},
            HTTP_X_FORWARDED_FOR="203.0.113.7",
        )
        bebas = self.client.post(
            url,
            {"new_password1": PASSWORD_BAHARU, "new_password2": PASSWORD_BAHARU},
            HTTP_X_FORWARDED_FOR="198.51.100.4",
        )
        self.assertEqual(sesak.status_code, 429)
        self.assertNotEqual(bebas.status_code, 429)
