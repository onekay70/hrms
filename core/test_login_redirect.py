"""Ujian laluan selepas log masuk.

Staf Django dihantar ke /admin/, pengguna portal ke dashboard.
Parameter ?next= mesti diutamakan untuk kedua-dua jenis pengguna.
"""

from django.contrib.auth.models import Permission, User
from django.test import TestCase
from django.urls import reverse

PASSWORD = "ujian-laluan-log-masuk"


class LoginRedirectTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staf = User.objects.create_user(
            username="staf-log-masuk", password=PASSWORD, is_staff=True
        )
        cls.staf.user_permissions.add(
            Permission.objects.get(codename="view_employee", content_type__app_label="core")
        )
        cls.staf_tanpa_izin = User.objects.create_user(
            username="staf-tanpa-izin-log-masuk", password=PASSWORD, is_staff=True
        )
        cls.pengguna = User.objects.create_user(
            username="pengguna-log-masuk", password=PASSWORD
        )

    def _login(self, user, next_url=None):
        url = reverse("login")
        if next_url:
            url = f"{url}?next={next_url}"
        return self.client.post(
            url, {"username": user.username, "password": PASSWORD}
        )

    def test_staf_dihantar_ke_admin(self):
        response = self._login(self.staf)
        self.assertRedirects(response, "/admin/", fetch_redirect_response=False)

    def test_pengguna_biasa_dihantar_ke_dashboard(self):
        response = self._login(self.pengguna)
        self.assertRedirects(
            response, reverse("dashboard"), fetch_redirect_response=False
        )

    def test_next_dihormati_untuk_staf(self):
        response = self._login(self.staf, next_url=reverse("employee_list"))
        self.assertRedirects(
            response, reverse("employee_list"), fetch_redirect_response=False
        )

    def test_next_dihormati_untuk_pengguna_biasa(self):
        response = self._login(self.pengguna, next_url=reverse("employee_list"))
        self.assertRedirects(
            response, reverse("employee_list"), fetch_redirect_response=False
        )

    def test_next_luar_tidak_diterima(self):
        response = self._login(self.staf, next_url="https://contoh.luar/masuk")
        self.assertRedirects(response, "/admin/", fetch_redirect_response=False)

    def test_next_ke_login_tidak_buat_gelung(self):
        response = self._login(self.pengguna, next_url=reverse("login"))
        self.assertRedirects(
            response, reverse("dashboard"), fetch_redirect_response=False
        )

    def test_kata_laluan_salah_papar_mesej(self):
        response = self.client.post(
            reverse("login"),
            {"username": self.pengguna.username, "password": "kata-laluan-salah"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "tidak betul")

    def test_staf_tanpa_izin_dihantar_ke_dashboard(self):
        response = self._login(self.staf_tanpa_izin)
        self.assertRedirects(
            response, reverse("dashboard"), fetch_redirect_response=False
        )

    def test_staf_tanpa_izin_sudah_masuk_dihantar_ke_dashboard(self):
        self.client.force_login(self.staf_tanpa_izin)
        response = self.client.get(reverse("login"))
        self.assertRedirects(
            response, reverse("dashboard"), fetch_redirect_response=False
        )

    def test_pengguna_sudah_masuk_tidak_nampak_borang(self):
        self.client.force_login(self.staf)
        response = self.client.get(reverse("login"))
        self.assertRedirects(response, "/admin/", fetch_redirect_response=False)

    def test_pengguna_biasa_sudah_masuk_dihantar_ke_dashboard(self):
        self.client.force_login(self.pengguna)
        response = self.client.get(reverse("login"))
        self.assertRedirects(
            response, reverse("dashboard"), fetch_redirect_response=False
        )
