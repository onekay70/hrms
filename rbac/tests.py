"""Ujian RBAC: registry.match, AccessContext, build_context, sync_groups dan view peranan."""

from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse

from governance.models import AuditLog
from . import registry, services
from .models import Role, RolePermission, UserRole


def buat_pengguna(username, kumpulan=None):
    user = User.objects.create_user(username=username, password="rahsia123")
    if kumpulan:
        grupo, _ = Group.objects.get_or_create(name=kumpulan)
        user.groups.add(grupo)
    return user


class RegistryMatchTests(TestCase):
    def test_laluan_dashboard(self):
        self.assertEqual(registry.match("/"), ("module", "dashboard"))
        self.assertEqual(registry.match("/dashboard/"), ("module", "dashboard"))

    def test_laluan_khusus_dashboard(self):
        self.assertEqual(registry.match("/employees/"), ("module", "employee_list"))
        self.assertEqual(registry.match("/employees/5/"), ("module", "employee_records"))

    def test_prefix_terpanjang_menang(self):
        # /appraisals/team/ mesti appraisal_team, bukan appraisal_admin.
        self.assertEqual(registry.match("/appraisals/team/"), ("module", "appraisal_team"))
        self.assertEqual(registry.match("/appraisals/"), ("module", "appraisal_admin"))
        self.assertEqual(registry.match("/appraisals/cycles/1/"), ("module", "appraisal_admin"))

    def test_laluan_leave(self):
        self.assertEqual(registry.match("/leave/approvals/"), ("module", "leave_approval"))
        self.assertEqual(registry.match("/leave/carry-forward/"), ("module", "annual_leave"))

    def test_self_service(self):
        for path in ("/ess/", "/documents/my/", "/onboarding/my/", "/offboarding/my/",
                     "/appraisals/my/", "/payslips/my/", "/notifications/", "/leave/my/"):
            self.assertEqual(registry.match(path), ("self", None), path)

    def test_dokumen_sendiri_adalah_self_pattern(self):
        self.assertEqual(registry.match("/documents/5/download/"), ("self", None))
        self.assertEqual(registry.match("/documents/5/sign/"), ("self", None))
        self.assertEqual(registry.match("/documents/versions/9/download/"), ("self", None))

    def test_dokumen_bukan_sendiri_adalah_modul(self):
        self.assertEqual(registry.match("/documents/"), ("module", "documents"))
        self.assertEqual(registry.match("/documents/compliance/"), ("module", "documents"))

    def test_exempt(self):
        for path in ("/login/", "/logout/", "/theme/", "/static/app.css", "/media/x.png", "/rbac/"):
            self.assertEqual(registry.match(path), ("exempt", None), path)

    def test_unmapped(self):
        self.assertEqual(registry.match("/laluan-tidak-wujud/"), ("unmapped", None))

    def test_semua_modul_ada_min_level(self):
        for modul in registry.MODULES:
            self.assertIn(modul["min_level"], registry.LEVELS, modul["code"])


class AccessContextTests(TestCase):
    def setUp(self):
        self.user = buat_pengguna("pengguna-ctx")

    def test_superuser_sentiasa_dibenarkan(self):
        superuser = User.objects.create_superuser(
            username="super-ctx", email="s@contoh.my", password="rahsia123")
        ctx = services.AccessContext(superuser, "employee", {})
        self.assertTrue(ctx.allows("payroll"))
        self.assertTrue(ctx.allows("payroll", write=True))
        self.assertEqual(ctx["level"], "hr")

    def test_tahap_kurang_ditolak_walaupun_ada_kebenaran(self):
        # Kebenaran payroll=manage tetapi tahap employee < min_level hr.
        ctx = services.AccessContext(self.user, "employee", {"payroll": "manage"})
        self.assertFalse(ctx.allows("payroll"))
        self.assertFalse(ctx.allows("payroll", write=True))

    def test_view_tidak_dibenarkan_tulis(self):
        ctx = services.AccessContext(self.user, "manager", {"leave_approval": "view"})
        self.assertTrue(ctx.allows("leave_approval"))
        self.assertFalse(ctx.allows("leave_approval", write=True))

    def test_manage_dibenarkan_tulis(self):
        ctx = services.AccessContext(self.user, "manager", {"leave_approval": "manage"})
        self.assertTrue(ctx.allows("leave_approval", write=True))

    def test_modul_tidak_dikenali_ditolak(self):
        ctx = services.AccessContext(self.user, "hr", {"payroll": "manage"})
        self.assertFalse(ctx.allows("modul-tidak-wujud"))

    def test_akses_item_ikut_akhiran(self):
        ctx = services.AccessContext(self.user, "manager", {"leave_approval": "manage"})
        self.assertTrue(ctx["leave_approval_manage"])
        self.assertTrue(ctx["leave_approval_view"])
        self.assertFalse(ctx["claims_approval_manage"])
        self.assertFalse(ctx["bukan-modul"])


class BuildContextTests(TestCase):
    def test_superuser_tahap_hr(self):
        superuser = User.objects.create_superuser(
            username="super-bc", email="s@contoh.my", password="rahsia123")
        ctx = services.build_context(superuser)
        self.assertEqual(ctx.level, "hr")
        self.assertTrue(ctx.is_superuser)

    def test_kumpulan_hr_admin_semua_modul_manage(self):
        user = buat_pengguna("hr-bc", kumpulan="HR Admin")
        ctx = services.build_context(user)
        self.assertEqual(ctx.level, "hr")
        for modul in registry.MODULES:
            self.assertTrue(ctx.allows(modul["code"], write=True), modul["code"])

    def test_kumpulan_manager_ikut_lalai(self):
        user = buat_pengguna("mgr-bc", kumpulan="Manager")
        ctx = services.build_context(user)
        self.assertEqual(ctx.level, "manager")
        self.assertTrue(ctx.allows("leave_approval", write=True))
        self.assertFalse(ctx.allows("payroll"))

    def test_tiada_kumpulan_employee(self):
        user = buat_pengguna("emp-bc")
        ctx = services.build_context(user)
        self.assertEqual(ctx.level, "employee")
        self.assertFalse(ctx.allows("dashboard"))

    def test_peranan_ditetapkan_menang_atas_kumpulan(self):
        peranan = Role.objects.create(name="PerananUjian", base_level="manager")
        RolePermission.objects.create(role=peranan, module="payroll", access="manage")
        user = buat_pengguna("tetap-bc", kumpulan="Employee")
        UserRole.objects.create(user=user, role=peranan)
        ctx = services.build_context(user)
        self.assertEqual(ctx.level, "manager")
        # Tahap manager lebih rendah daripada min_level payroll (hr): ditolak.
        self.assertFalse(ctx.allows("payroll", write=True))

    def test_peranan_hr_dengan_kebenaran_payroll(self):
        peranan = Role.objects.create(name="PegawaiGaji", base_level="hr")
        RolePermission.objects.create(role=peranan, module="payroll", access="manage")
        user = buat_pengguna("gaji-bc")
        UserRole.objects.create(user=user, role=peranan)
        ctx = services.build_context(user)
        self.assertTrue(ctx.allows("payroll", write=True))
        self.assertFalse(ctx.allows("documents", write=True))


class LegacyRoleNameTests(TestCase):
    def test_keutamaan_hr_atas_manager(self):
        user = User.objects.create_user(username="dua-kumpulan", password="rahsia123")
        for nama in ("Manager", "HR Admin"):
            grupo, _ = Group.objects.get_or_create(name=nama)
            user.groups.add(grupo)
        self.assertEqual(services.legacy_role_name(user), "HR Admin")

    def test_tiada_kumpulan_employee(self):
        user = buat_pengguna("tiada-kumpulan")
        self.assertEqual(services.legacy_role_name(user), "Employee")


class SyncGroupsTests(TestCase):
    def test_sync_tambah_kumpulan_sasaran_dan_buang_lain(self):
        user = buat_pengguna("sync-user", kumpulan="Employee")
        peranan_hr = Role.objects.create(name="HRDeluxe", base_level="hr")
        services.sync_groups(user, peranan_hr)
        names = set(user.groups.values_list("name", flat=True))
        self.assertIn("HR Admin", names)
        self.assertNotIn("Employee", names)
        self.assertNotIn("Manager", names)

    def test_sync_manager(self):
        user = buat_pengguna("sync-mgr")
        peranan = Role.objects.create(name="MgrUjian", base_level="manager")
        services.sync_groups(user, peranan)
        names = set(user.groups.values_list("name", flat=True))
        self.assertEqual(names, {"Manager"})


class AsasViewRbacTests(TestCase):
    def setUp(self):
        self.superuser = User.objects.create_superuser(
            username="super-view", email="s@contoh.my", password="rahsia123")
        self.biasa = buat_pengguna("biasa-view", kumpulan="HR Admin")
        self.peranan = Role.objects.create(name="PerananView", base_level="manager")


class ViewPerananTests(AsasViewRbacTests):
    def test_tanpa_log_masuk_dihantar_ke_login(self):
        response = self.client.get(reverse("rbac:role_list"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response["Location"])

    def test_bukan_superuser_403(self):
        self.client.force_login(self.biasa)
        response = self.client.get(reverse("rbac:role_list"))
        self.assertEqual(response.status_code, 403)

    def test_superuser_lihat_senarai(self):
        self.client.force_login(self.superuser)
        response = self.client.get(reverse("rbac:role_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "PerananView")

    def test_superuser_cipta_peranan(self):
        self.client.force_login(self.superuser)
        response = self.client.post(reverse("rbac:role_list"), {
            "name": "PerananBaharu", "base_level": "employee", "description": "Ujian"})
        baharu = Role.objects.get(name="PerananBaharu")
        self.assertRedirects(response, reverse("rbac:role_edit", args=[baharu.pk]))
        self.assertTrue(AuditLog.objects.filter(model_name="RBAC").exists())

    def test_cipta_nama_duplikat_ditolak(self):
        self.client.force_login(self.superuser)
        self.client.post(reverse("rbac:role_list"), {
            "name": "perananview", "base_level": "employee"})
        self.assertEqual(Role.objects.filter(name__iexact="PerananView").count(), 1)

    def test_cipta_nama_kosong_ditolak(self):
        jumlah_sebelum = Role.objects.filter(name__iexact="PerananView").count()
        self.client.force_login(self.superuser)
        self.client.post(reverse("rbac:role_list"), {"name": "  ", "base_level": "employee"})
        # Migrasi cipta peranan lalai; semak tiada peranan tanpa nama tercipta.
        self.assertEqual(Role.objects.filter(name="").count(), 0)
        self.assertEqual(Role.objects.filter(name__iexact="PerananView").count(), jumlah_sebelum)

    def test_sunting_simpan_kebenaran(self):
        self.client.force_login(self.superuser)
        self.client.post(reverse("rbac:role_edit", args=[self.peranan.pk]), {
            "description": "Diubah", "base_level": "manager", "is_active": "on",
            "mod_leave_approval": "manage", "mod_payroll": "manage"})
        self.peranan.refresh_from_db()
        self.assertEqual(self.peranan.description, "Diubah")
        # Payroll perlu tahap hr; peranan tahap manager tidak boleh dapatnya.
        self.assertTrue(RolePermission.objects.filter(role=self.peranan, module="leave_approval").exists())
        self.assertFalse(RolePermission.objects.filter(role=self.peranan, module="payroll").exists())

    def test_peranan_hr_admin_dikunci(self):
        # Migrasi sudah cipta peranan HR Admin sistem; guna yang sedia ada.
        terkunci = Role.objects.get(name="HR Admin")
        self.assertTrue(terkunci.is_system)
        asal_level = terkunci.base_level
        self.client.force_login(self.superuser)
        self.client.post(reverse("rbac:role_edit", args=[terkunci.pk]), {
            "description": "Cuba ubah", "base_level": "employee"})
        terkunci.refresh_from_db()
        self.assertEqual(terkunci.base_level, asal_level)
        self.assertNotEqual(terkunci.description, "Cuba ubah")

    def test_padam_peranan_biasa(self):
        self.client.force_login(self.superuser)
        response = self.client.post(reverse("rbac:role_delete", args=[self.peranan.pk]))
        self.assertRedirects(response, reverse("rbac:role_list"))
        self.assertFalse(Role.objects.filter(pk=self.peranan.pk).exists())

    def test_padam_peranan_sistem_ditolak(self):
        sistem = Role.objects.create(name="PerananSistem", base_level="employee", is_system=True)
        self.client.force_login(self.superuser)
        self.client.post(reverse("rbac:role_delete", args=[sistem.pk]))
        self.assertTrue(Role.objects.filter(pk=sistem.pk).exists())

    def test_padam_peranan_digunakan_ditolak(self):
        UserRole.objects.create(user=self.biasa, role=self.peranan)
        self.client.force_login(self.superuser)
        self.client.post(reverse("rbac:role_delete", args=[self.peranan.pk]))
        self.assertTrue(Role.objects.filter(pk=self.peranan.pk).exists())

    def test_tetapkan_peranan_pengguna(self):
        self.client.force_login(self.superuser)
        response = self.client.post(reverse("rbac:user_assign"), {
            "user_id": self.biasa.pk, "role": self.peranan.pk})
        self.assertRedirects(response, reverse("rbac:user_assign"))
        self.assertEqual(UserRole.objects.get(user=self.biasa).role, self.peranan)
        # sync_groups selaraskan kumpulan dengan tahap peranan (manager).
        self.assertIn("Manager", set(self.biasa.groups.values_list("name", flat=True)))

    def test_buang_peranan_pengguna(self):
        UserRole.objects.create(user=self.biasa, role=self.peranan)
        self.client.force_login(self.superuser)
        self.client.post(reverse("rbac:user_assign"), {"user_id": self.biasa.pk, "role": ""})
        self.assertFalse(UserRole.objects.filter(user=self.biasa).exists())

    def test_tetapkan_peranan_tidak_aktif_404(self):
        peranan_pasif = Role.objects.create(
            name="PerananPasif", base_level="employee", is_active=False)
        self.client.force_login(self.superuser)
        response = self.client.post(reverse("rbac:user_assign"), {
            "user_id": self.biasa.pk, "role": peranan_pasif.pk})
        self.assertEqual(response.status_code, 404)
