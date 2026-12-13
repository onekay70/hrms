"""Ujian middleware peranan: halang modul, laluan self/exempt, dan context processor."""

from django.contrib.auth.models import Group, User
from django.test import RequestFactory, TestCase
from django.urls import reverse

from .context_processors import roles as peranan_context
from .middleware import RoleAccessMiddleware, get_role


def buat_pengguna(username, kumpulan=None, superuser=False, is_staff=False):
    if superuser:
        user = User.objects.create_superuser(
            username=username, email=f"{username}@contoh.my", password="rahsia123")
    else:
        user = User.objects.create_user(
            username=username, password="rahsia123", is_staff=is_staff)
    if kumpulan:
        grupo, _ = Group.objects.get_or_create(name=kumpulan)
        user.groups.add(grupo)
    return user


class MiddlewareAsasTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.dilihat = []

        def get_response(request):
            from django.http import HttpResponse
            self.dilihat.append(request.path_info)
            return HttpResponse("ok")

        self.middleware = RoleAccessMiddleware(get_response)
        self.hr = buat_pengguna("mw-hr", kumpulan="HR Admin")
        self.manager = buat_pengguna("mw-mgr", kumpulan="Manager")
        self.pekerja = buat_pengguna("mw-emp", kumpulan="Employee")
        self.superuser = buat_pengguna("mw-super", superuser=True)

    def _jalankan(self, user, path, method="get", **extra):
        request = getattr(self.factory, method)(path, **extra)
        request.user = user
        request.path_info = path
        # Middleware guna session untuk mesej; sediakan session kosong.
        session = self.client.session
        request.session = session
        return self.middleware(request)

    def test_tanpa_log_masuk_diluluskan_ke_view(self):
        # RequestFactory tanpa user: guna AnonymousUser sebenar.
        from django.contrib.auth.models import AnonymousUser
        request = self.factory.get("/payroll/")
        request.user = AnonymousUser()
        request.path_info = "/payroll/"
        response = self.middleware(request)
        self.assertEqual(response.status_code, 200)

    def test_superuser_diluluskan_semua(self):
        response = self._jalankan(self.superuser, "/payroll/", method="post")
        self.assertEqual(response.status_code, 200)

    def test_hr_diluluskan_modul_hr(self):
        response = self._jalankan(self.hr, "/payroll/", method="get")
        self.assertEqual(response.status_code, 200)
        response = self._jalankan(self.hr, "/payroll/", method="post")
        self.assertEqual(response.status_code, 200)

    def test_pekerja_dihantar_ke_portal_untuk_modul_hr(self):
        response = self._jalankan(self.pekerja, "/payroll/", method="get")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/ess/")

    def test_manager_tidak_boleh_payroll(self):
        response = self._jalankan(self.manager, "/payroll/", method="post")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/ess/")

    def test_manager_boleh_kelulusan_cuti(self):
        response = self._jalankan(self.manager, "/leave/approvals2/", method="post")
        # leave_approval ialah modul manager dengan kebenaran manage.
        self.assertEqual(response.status_code, 200)

    def test_manager_baca_dashboard(self):
        response = self._jalankan(self.manager, "/dashboard/", method="get")
        self.assertEqual(response.status_code, 200)

    def test_pekerja_dashboard_dihantar_portal(self):
        response = self._jalankan(self.pekerja, "/dashboard/", method="get")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/ess/")

    def test_laluan_self_diluluskan_untuk_pekerja(self):
        for path in ("/ess/", "/notifications/", "/documents/my/"):
            response = self._jalankan(self.pekerja, path, method="get")
            self.assertEqual(response.status_code, 200, path)

    def test_laluan_exempt_diluluskan(self):
        response = self._jalankan(self.pekerja, "/theme/", method="get")
        self.assertEqual(response.status_code, 200)

    def test_dokumen_sendiri_diluluskan_untuk_pekerja(self):
        response = self._jalankan(self.pekerja, "/documents/5/download/", method="get")
        self.assertEqual(response.status_code, 200)
        response = self._jalankan(self.pekerja, "/documents/5/sign/", method="post")
        self.assertEqual(response.status_code, 200)

    def test_unmapped_untuk_manager_diluluskan_pekerja_dihantar(self):
        response = self._jalankan(self.manager, "/laluan-bebas/", method="get")
        self.assertEqual(response.status_code, 200)
        response = self._jalankan(self.pekerja, "/laluan-bebas/", method="get")
        self.assertEqual(response.status_code, 302)

    def test_admin_staf_diluluskan_bukan_staf_dihantar(self):
        staf = buat_pengguna("mw-staf", is_staff=True)
        response = self._jalankan(staf, "/admin/", method="get")
        self.assertEqual(response.status_code, 200)
        response = self._jalankan(self.pekerja, "/admin/", method="get")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/ess/")

    def test_tulis_view_only_dihantar_balik_dengan_mesej(self):
        # Manager ada dashboard=view sahaja dan min_level manager.
        # Middleware tulis mesej ralat, jadi request perlu storage mesej.
        from django.contrib.messages.storage.fallback import FallbackStorage
        request = self.factory.post("/dashboard/", HTTP_REFERER="/dashboard/")
        request.user = self.manager
        request.path_info = "/dashboard/"
        request.session = self.client.session
        request._messages = FallbackStorage(request)
        response = self.middleware(request)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/dashboard/")

    def test_rbac_dan_role_ditetapkan_pada_request(self):
        request = self.factory.get("/ess/")
        request.user = self.manager
        request.path_info = "/ess/"
        request.session = self.client.session
        self.middleware(request)
        self.assertEqual(request.role, "Manager")
        self.assertEqual(request.rbac.level, "manager")

    def test_get_role_ikut_kumpulan(self):
        self.assertEqual(get_role(self.hr), "HR Admin")
        self.assertEqual(get_role(self.manager), "Manager")
        self.assertEqual(get_role(self.pekerja), "Employee")
        self.assertEqual(get_role(self.superuser), "HR Admin")


class ContextProcessorTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()

    def _panggil(self, user):
        request = self.factory.get("/")
        request.user = user
        return peranan_context(request)

    def test_superuser_adalah_hr(self):
        hasil = self._panggil(buat_pengguna("cp-super", superuser=True))
        self.assertTrue(hasil["is_hr_admin"])
        self.assertFalse(hasil["is_employee_role"])

    def test_hr_admin_adalah_hr(self):
        hasil = self._panggil(buat_pengguna("cp-hr", kumpulan="HR Admin"))
        self.assertTrue(hasil["is_hr_admin"])
        self.assertFalse(hasil["is_employee_role"])

    def test_manager(self):
        hasil = self._panggil(buat_pengguna("cp-mgr", kumpulan="Manager"))
        self.assertFalse(hasil["is_hr_admin"])
        self.assertTrue(hasil["is_manager"])
        self.assertFalse(hasil["is_employee_role"])

    def test_pekerja_biasa(self):
        hasil = self._panggil(buat_pengguna("cp-emp", kumpulan="Employee"))
        self.assertFalse(hasil["is_hr_admin"])
        self.assertFalse(hasil["is_manager"])
        self.assertTrue(hasil["is_employee_role"])

    def test_tanpa_log_masuk_semua_false(self):
        from django.contrib.auth.models import AnonymousUser
        hasil = self._panggil(AnonymousUser())
        self.assertFalse(hasil["is_hr_admin"])
        self.assertFalse(hasil["is_manager"])
        self.assertFalse(hasil["is_employee_role"])

    def test_hr_juga_manager_kekal_hr(self):
        user = buat_pengguna("cp-dua", kumpulan="HR Admin")
        grupo, _ = Group.objects.get_or_create(name="Manager")
        user.groups.add(grupo)
        hasil = self._panggil(user)
        self.assertTrue(hasil["is_hr_admin"])
        self.assertTrue(hasil["is_manager"])
        self.assertFalse(hasil["is_employee_role"])


class IntegrasiMiddlewareTests(TestCase):
    """Ujian melalui client sebenar untuk laluan HR dan portal."""

    def setUp(self):
        self.hr = buat_pengguna("int-hr", kumpulan="HR Admin")
        self.pekerja = buat_pengguna("int-emp", kumpulan="Employee")

    def test_pekerja_ke_modul_payroll_dihantar_portal(self):
        self.client.force_login(self.pekerja)
        response = self.client.get("/payroll/")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/ess/")

    def test_pekerja_ke_notifications_diluluskan(self):
        self.client.force_login(self.pekerja)
        response = self.client.get(reverse("notifications:list"))
        self.assertEqual(response.status_code, 200)

    def test_hr_ke_notifications_diluluskan(self):
        self.client.force_login(self.hr)
        response = self.client.get(reverse("notifications:list"))
        self.assertEqual(response.status_code, 200)
