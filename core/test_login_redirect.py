"""Ujian laluan selepas log masuk.

Staf Django dihantar ke /admin/, pengguna portal ke dashboard.
Parameter ?next= mesti diutamakan untuk kedua-dua jenis pengguna.
"""

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

PASSWORD = "ujian-laluan-log-masuk"


class LoginRedirectTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staf = User.objects.create_user(
            username="staf-log-masuk", password=PASSWORD, is_staff=True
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
