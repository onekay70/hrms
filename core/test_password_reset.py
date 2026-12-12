"""Ujian set semula kata laluan melalui e-mel."""

import re

from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase
from django.urls import reverse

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
