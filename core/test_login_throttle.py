"""Ujian had cubaan log masuk.

Selepas beberapa cubaan gagal, akaun dan IP disekat sementara.
Kiraan bermula semula selepas log masuk berjaya atau selepas tempoh tamat.
"""

from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .login_throttle import HAD_IP, HAD_PENGGUNA, TETAPAN_MINIT
from .models import LoginFailure

PASSWORD = "ujian-had-cubaan"


class LoginThrottleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.pengguna = User.objects.create_user(
            username="pengguna-had", password=PASSWORD
        )

    def _cuba(self, password, username="pengguna-had", ip="127.0.0.1", **header):
        return self.client.post(
            reverse("login"),
            {"username": username, "password": password},
            REMOTE_ADDR=ip,
            **header,
        )

    def _gagal(self, kali=HAD_PENGGUNA, ip="127.0.0.1"):
        for _ in range(kali):
            self._cuba("kata-laluan-salah", ip=ip)

    def test_sekat_selepas_had_cubaan(self):
        self._gagal()
        response = self._cuba(PASSWORD)
        self.assertEqual(response.status_code, 429)
        self.assertContains(response, "Terlalu banyak cubaan log masuk", status_code=429)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_kata_laluan_betul_diterima_sebelum_had(self):
        self._gagal(HAD_PENGGUNA - 1)
        response = self._cuba(PASSWORD)
        self.assertEqual(response.status_code, 302)
        self.assertIn("_auth_user_id", self.client.session)

    def test_log_masuk_berjaya_kosongkan_kiraan(self):
        self._gagal(HAD_PENGGUNA - 1)
        self._cuba(PASSWORD)
        self.assertFalse(
            LoginFailure.objects.filter(username="pengguna-had").exists()
        )

    def test_cubaan_lama_tidak_menyekat(self):
        self._gagal()
        LoginFailure.objects.update(
            created_at=timezone.now() - timedelta(minutes=TETAPAN_MINIT + 1)
        )
        response = self._cuba(PASSWORD)
        self.assertEqual(response.status_code, 302)

    def test_ip_lain_tidak_terkesan(self):
        self._gagal()
        response = self._cuba(PASSWORD, ip="10.0.0.9")
        self.assertEqual(response.status_code, 302)

    def test_had_ip_untuk_nama_pengguna_lain(self):
        for i in range(HAD_IP):
            self._cuba("kata-laluan-salah", username=f"teka-{i}")
        response = self._cuba(PASSWORD)
        self.assertEqual(response.status_code, 429)

    def test_header_proksi_diabaikan_secara_lalai(self):
        for i in range(HAD_PENGGUNA):
            self._cuba(
                "kata-laluan-salah", HTTP_X_FORWARDED_FOR=f"203.0.113.{i}"
            )
        response = self._cuba(PASSWORD)
        self.assertEqual(response.status_code, 429)

    @override_settings(TRUST_X_FORWARDED_FOR=True)
    def test_ip_proksi_dipakai_bila_dipercayai(self):
        for _ in range(HAD_PENGGUNA):
            self._cuba("kata-laluan-salah", HTTP_X_FORWARDED_FOR="203.0.113.7")
        sesak = self._cuba(PASSWORD, HTTP_X_FORWARDED_FOR="203.0.113.7")
        bebas = self._cuba(PASSWORD, HTTP_X_FORWARDED_FOR="198.51.100.4")
        self.assertEqual(sesak.status_code, 429)
        self.assertEqual(bebas.status_code, 302)

    def test_mesej_ralat_masih_umum(self):
        response = self._cuba("kata-laluan-salah")
        self.assertContains(response, "tidak betul")
        self.assertNotContains(response, "Terlalu banyak")

    def test_ip_kosong_tidak_disekat_bersama(self):
        # Tiada REMOTE_ADDR: pengguna berbeza tidak boleh gabungkan kiraan.
        for i in range(HAD_PENGGUNA):
            self.client.post(
                reverse("login"),
                {"username": f"tanpa-ip-{i}", "password": "salah"},
                REMOTE_ADDR="",
            )
        # Pengguna sebenar tanpa IP masih boleh login.
        response = self.client.post(
            reverse("login"),
            {"username": "pengguna-had", "password": PASSWORD},
            REMOTE_ADDR="",
        )
        self.assertEqual(response.status_code, 302)
