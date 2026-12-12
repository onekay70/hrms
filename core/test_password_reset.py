"""Ujian set semula kata laluan melalui e-mel."""

import logging
import re
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from governance.models import AuditLog
from .login_throttle import HAD_RESET, TETAPAN_MINIT
from .models import PasswordResetRequest

PASSWORD_LAMA = "ujian-lupa-lama"
PASSWORD_BAHARU = "kata-laluan-baharu-2026"


class PasswordResetTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.pengguna = User.objects.create_user(
            username="pengguna-lupa",
            password=PASSWORD_LAMA,
            email="pengguna-lupa@contoh.my",
        )

    def _minta_pautan(self, email):
        return self.client.post(reverse("password_reset"), {"email": email})

    def test_halaman_lupa_kata_laluan_boleh_dibuka(self):
        response = self.client.get(reverse("password_reset"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Lupa kata laluan")

    def test_pautan_pada_halaman_log_masuk(self):
        response = self.client.get(reverse("login"))
        self.assertContains(response, reverse("password_reset"))

    def test_e_mel_dihantar_untuk_akaun_wujud(self):
        response = self._minta_pautan("pengguna-lupa@contoh.my")
        self.assertRedirects(response, reverse("password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("pengguna-lupa@contoh.my", mail.outbox[0].to)

    def test_e_mel_tidak_dihantar_untuk_akaun_tiada(self):
        response = self._minta_pautan("tiada@contoh.my")
        self.assertRedirects(response, reverse("password_reset_done"))
        self.assertEqual(len(mail.outbox), 0)

    def test_tukar_kata_laluan_melalui_pautan(self):
        self._minta_pautan("pengguna-lupa@contoh.my")
        path = re.search(r"/set-semula/\S+", mail.outbox[0].body).group(0)
        # Ikut lencongan token ke borang kata laluan baharu.
        halaman = self.client.get(path, follow=True)
        self.assertEqual(halaman.status_code, 200)
        borang = halaman.request["PATH_INFO"]
        response = self.client.post(
            borang,
            {"new_password1": PASSWORD_BAHARU, "new_password2": PASSWORD_BAHARU},
        )
        self.assertRedirects(response, reverse("password_reset_complete"))
        self.pengguna.refresh_from_db()
        self.assertTrue(self.pengguna.check_password(PASSWORD_BAHARU))
        self.assertTrue(
            self.client.login(username="pengguna-lupa", password=PASSWORD_BAHARU)
        )


class PasswordResetThrottleTests(TestCase):
    """Had permintaan set semula, supaya e-mel tidak boleh dihantar berulang."""

    def _minta(self, ip="127.0.0.1"):
        return self.client.post(
            reverse("password_reset"),
            {"email": "tiada@contoh.my"},
            REMOTE_ADDR=ip,
        )

    def test_sekat_selepas_had_permintaan(self):
        for _ in range(HAD_RESET):
            self._minta()
        response = self._minta()
        self.assertEqual(response.status_code, 429)
        self.assertContains(
            response, "Terlalu banyak permintaan set semula", status_code=429
        )

    def test_ip_lain_tidak_terkesan(self):
        for _ in range(HAD_RESET):
            self._minta()
        self.assertEqual(self._minta(ip="10.0.0.9").status_code, 302)

    def test_permintaan_lama_tidak_menyekat(self):
        for _ in range(HAD_RESET):
            self._minta()
        PasswordResetRequest.objects.update(
            created_at=timezone.now() - timedelta(minutes=TETAPAN_MINIT + 1)
        )
        self.assertEqual(self._minta().status_code, 302)

    def test_ip_kosong_tidak_direkod_atau_disekat(self):
        for _ in range(HAD_RESET):
            response = self.client.post(
                reverse("password_reset"),
                {"email": "tiada@contoh.my"},
                REMOTE_ADDR="",
            )
            self.assertEqual(response.status_code, 302)
        self.assertEqual(PasswordResetRequest.objects.count(), 0)


class PasswordResetAuditLogTests(TestCase):
    def test_ralat_auditlog_dilog(self):
        with patch.object(AuditLog.objects, "create", side_effect=RuntimeError("boom")) as m:
            m.side_effect = RuntimeError("boom")
            with self.assertLogs("core.views", level=logging.ERROR) as cm:
                response = self.client.post(reverse("password_reset"), {"email": "tiada@contoh.my"})
            self.assertEqual(response.status_code, 302)
            self.assertTrue(any("AuditLog" in line for line in cm.output))
