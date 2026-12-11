"""Ujian keutamaan tema pada akaun pengguna."""

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import UserPreference

PASSWORD = "ujian-tema-akaun"


class ThemePreferenceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.pengguna = User.objects.create_user(
            username="pengguna-tema", password=PASSWORD
        )

    def test_tema_disimpan_pada_akaun(self):
        self.client.force_login(self.pengguna)
        response = self.client.post(reverse("theme_save"), {"theme": "gelap"})
        self.assertEqual(response.status_code, 204)
        self.assertEqual(
            UserPreference.objects.get(user=self.pengguna).theme, "gelap"
        )

    def test_tema_tidak_sah_ditolak(self):
        self.client.force_login(self.pengguna)
        response = self.client.post(reverse("theme_save"), {"theme": "biru"})
        self.assertEqual(response.status_code, 400)
        self.assertFalse(UserPreference.objects.filter(user=self.pengguna).exists())

    def test_hanya_terima_post(self):
        self.client.force_login(self.pengguna)
        self.assertEqual(self.client.get(reverse("theme_save")).status_code, 405)

    def test_tamu_dihantar_ke_login(self):
        response = self.client.post(reverse("theme_save"), {"theme": "gelap"})
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)

    def test_halaman_guna_tema_akaun(self):
        UserPreference.objects.create(user=self.pengguna, theme="gelap")
        self.client.force_login(self.pengguna)
        response = self.client.get("/ess/")
        self.assertContains(response, 'data-bs-theme="dark"')

    def test_tanpa_tema_akaun_tiada_atribut(self):
        self.client.force_login(self.pengguna)
        response = self.client.get("/ess/")
        self.assertContains(response, '<html lang="ms">')

    def test_tema_akaun_boleh_ditukar(self):
        UserPreference.objects.create(user=self.pengguna, theme="gelap")
        self.client.force_login(self.pengguna)
        self.client.post(reverse("theme_save"), {"theme": "cerah"})
        self.assertEqual(
            UserPreference.objects.get(user=self.pengguna).theme, "cerah"
        )
