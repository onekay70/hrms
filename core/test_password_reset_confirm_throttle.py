"""Ujian had cubaan pada borang kata laluan baharu.

Setiap POST ke borang tetapkan kata laluan baharu dikira. Selepas had
dicapai, permintaan seterusnya disekat dengan 429.
"""

import re
from datetime import timedelta

from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .login_throttle import HAD_RESET, TETAPAN_MINIT
from .models import PasswordResetConfirmAttempt


class PasswordResetConfirmThrottleTests(TestCase):
    def setUp(self):
        self.pengguna = User.objects.create_user(
            username="pengguna-sahkan",
            password="kata-laluan-lama",
            email="sahkan@contoh.my",
        )

    def _siapkan_pautan(self):
        """Minta pautan set semula dan buka borang. Pulangkan URL borang."""
        self.client.post(reverse("password_reset"), {"email": "sahkan@contoh.my"})
        self.assertEqual(len(mail.outbox), 1)
        path = re.search(r"/set-semula/\S+", mail.outbox[0].body).group(0)
        halaman = self.client.get(path, follow=True)
        self.assertEqual(halaman.status_code, 200)
        return halaman.request["PATH_INFO"]

    def test_sekat_selepas_had_cubaan(self):
        borang_url = self._siapkan_pautan()
        for _ in range(HAD_RESET):
            response = self.client.post(
                borang_url, {"new_password1": "x", "new_password2": "y"}
            )
            self.assertEqual(response.status_code, 200)
        response = self.client.post(
            borang_url, {"new_password1": "x", "new_password2": "y"}
        )
        self.assertEqual(response.status_code, 429)
        self.assertContains(response, "Terlalu banyak cubaan", status_code=429)

    def test_ip_lain_tidak_terkesan(self):
        borang_url = self._siapkan_pautan()
        for _ in range(HAD_RESET):
            self.client.post(
                borang_url,
                {"new_password1": "x", "new_password2": "y"},
                REMOTE_ADDR="127.0.0.1",
            )
        response = self.client.post(
            borang_url,
            {"new_password1": "x", "new_password2": "y"},
            REMOTE_ADDR="10.0.0.9",
        )
        self.assertEqual(response.status_code, 200)

    def test_cubaan_lama_tidak_menyekat(self):
        borang_url = self._siapkan_pautan()
        for _ in range(HAD_RESET):
            self.client.post(borang_url, {"new_password1": "x", "new_password2": "y"})
        PasswordResetConfirmAttempt.objects.update(
            created_at=timezone.now() - timedelta(minutes=TETAPAN_MINIT + 1)
        )
        response = self.client.post(
            borang_url, {"new_password1": "x", "new_password2": "y"}
        )
        self.assertEqual(response.status_code, 200)

    def test_header_proksi_diabaikan_secara_lalai(self):
        borang_url = self._siapkan_pautan()
        for i in range(HAD_RESET):
            self.client.post(
                borang_url,
                {"new_password1": "x", "new_password2": "y"},
                HTTP_X_FORWARDED_FOR=f"203.0.113.{i}",
            )
        response = self.client.post(
            borang_url, {"new_password1": "x", "new_password2": "y"}
        )
        self.assertEqual(response.status_code, 429)

    @override_settings(TRUST_X_FORWARDED_FOR=True)
    def test_ip_proksi_dipakai_bila_dipercayai(self):
        borang_url = self._siapkan_pautan()
        for _ in range(HAD_RESET):
            self.client.post(
                borang_url,
                {"new_password1": "x", "new_password2": "y"},
                HTTP_X_FORWARDED_FOR="203.0.113.7",
            )
        sesak = self.client.post(
            borang_url,
            {"new_password1": "x", "new_password2": "y"},
            HTTP_X_FORWARDED_FOR="203.0.113.7",
        )
        bebas = self.client.post(
            borang_url,
            {"new_password1": "x", "new_password2": "y"},
            HTTP_X_FORWARDED_FOR="198.51.100.4",
        )
        self.assertEqual(sesak.status_code, 429)
        self.assertEqual(bebas.status_code, 200)
