"""Ujian tadbir urus: lantikan manager jabatan, audit log isyarat, dan tapisan audit."""

from datetime import date
from decimal import Decimal as D

from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse

from core.models import Department, Employee
from .middleware import AuditContextMiddleware, get_current_request
from .models import AuditLog, DepartmentManager
from .signals import snapshot


def buat_pekerja(emp_no="GOV-1", nama="Siti", **ubah):
    data = dict(emp_no=emp_no, first_name=nama, last_name="Aminah",
                email=f"{emp_no.lower()}@contoh.my", job_title="Kerani",
                hire_date=date(2021, 1, 1), basic_salary=D("3000"))
    data.update(ubah)
    return Employee.objects.create(**data)


def buat_hr(username="hr"):
    grupo, _ = Group.objects.get_or_create(name="HR Admin")
    user = User.objects.create_user(username=username, password="rahsia123")
    user.groups.add(grupo)
    return user


class AsasGovernanceTests(TestCase):
    def setUp(self):
        self.hr = User.objects.create_superuser(
            username="superhr", email="super@contoh.my", password="rahsia123")
        self.jabatan = Department.objects.create(name="Operasi")
        self.manager = User.objects.create_user(username="manager", password="rahsia123")
        grupo, _ = Group.objects.get_or_create(name="Manager")
        self.manager.groups.add(grupo)


class LantikanManagerTests(AsasGovernanceTests):
    def test_tanpa_log_masuk_dihantar_ke_login(self):
        response = self.client.get(reverse("governance:manager_assignments"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response["Location"])

    def test_bukan_hr_tidak_boleh_lihat_lantikan(self):
        self.client.force_login(self.manager)
        response = self.client.get(reverse("governance:manager_assignments"))
        # Middleware RBAC hantar bukan HR ke portal sebelum view berjalan.
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/ess/")

    def test_hr_boleh_lihat_halaman_lantikan(self):
        self.client.force_login(self.hr)
        response = self.client.get(reverse("governance:manager_assignments"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Operasi")

    def test_hr_lantik_manager(self):
        self.client.force_login(self.hr)
        response = self.client.post(reverse("governance:manager_assignments"), {
            "department": self.jabatan.pk, "manager": self.manager.pk})
        self.assertRedirects(response, reverse("governance:manager_assignments"))
        row = DepartmentManager.objects.get()
        self.assertEqual(row.department, self.jabatan)
        self.assertEqual(row.manager, self.manager)

    def test_lantik_dua_kali_tiada_duplikat(self):
        self.client.force_login(self.hr)
        for _ in range(2):
            self.client.post(reverse("governance:manager_assignments"), {
                "department": self.jabatan.pk, "manager": self.manager.pk})
        self.assertEqual(DepartmentManager.objects.count(), 1)

    def test_keluarkan_manager(self):
        row = DepartmentManager.objects.create(department=self.jabatan, manager=self.manager)
        self.client.force_login(self.hr)
        self.client.post(reverse("governance:manager_assignments"), {"remove_id": row.pk})
        self.assertEqual(DepartmentManager.objects.count(), 0)

    def test_jabatan_sama_terima_dua_manager(self):
        manager2 = User.objects.create_user(username="manager2", password="rahsia123")
        grupo, _ = Group.objects.get_or_create(name="Manager")
        manager2.groups.add(grupo)
        DepartmentManager.objects.create(department=self.jabatan, manager=self.manager)
        DepartmentManager.objects.create(department=self.jabatan, manager=manager2)
        self.assertEqual(DepartmentManager.objects.filter(department=self.jabatan).count(), 2)


class AuditLogModelTests(AsasGovernanceTests):
    def test_changes_senarai_medan_berubah_sahaja(self):
        log = AuditLog.objects.create(
            action="update", model_name="Pekerja",
            old_values={"first_name": "Siti", "status": "active"},
            new_values={"first_name": "Siti", "status": "resigned"})
        changes = log.changes
        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0]["field"], "status")
        self.assertEqual(changes[0]["old"], "active")
        self.assertEqual(changes[0]["new"], "resigned")

    def test_changes_kosong_apabila_tiada_perubahan(self):
        log = AuditLog.objects.create(
            action="update", model_name="Pekerja",
            old_values={"a": 1}, new_values={"a": 1})
        self.assertEqual(log.changes, [])

    def test_str_audit_log(self):
        log = AuditLog.objects.create(action="create", model_name="Pekerja")
        self.assertIn("create Pekerja", str(log))


class IsyaratAuditTests(AsasGovernanceTests):
    def _log_pekerja(self, action):
        # verbose_name title-cased oleh write_log: Employee -> "Employee".
        return AuditLog.objects.filter(model_name="Employee", action=action)

    def test_cipta_pekerja_wujud_log_create(self):
        pekerja = buat_pekerja()
        log = self._log_pekerja("create").get(object_id=str(pekerja.pk))
        self.assertEqual(log.object_id, str(pekerja.pk))
        self.assertEqual(log.new_values.get("emp_no"), "GOV-1")
        self.assertEqual(log.description, str(pekerja))

    def test_kemas_kini_pekerja_wujud_log_update_dengan_nilai_lama(self):
        pekerja = buat_pekerja()
        AuditLog.objects.all().delete()
        pekerja.first_name = "Baru"
        pekerja.save()
        log = self._log_pekerja("update").get(object_id=str(pekerja.pk))
        self.assertEqual(log.old_values.get("first_name"), "Siti")
        self.assertEqual(log.new_values.get("first_name"), "Baru")

    def test_padam_pekerja_wujud_log_delete(self):
        pekerja = buat_pekerja()
        pk = pekerja.pk  # pk menjadi None selepas delete()
        AuditLog.objects.all().delete()
        pekerja.delete()
        log = self._log_pekerja("delete").get(object_id=str(pk))
        self.assertEqual(log.old_values.get("first_name"), "Siti")

    def test_cipta_jabatan_wujud_log(self):
        jabatan_baru = Department.objects.create(name="Kewangan")
        log = AuditLog.objects.filter(action="create", object_id=str(jabatan_baru.pk)).first()
        self.assertIsNotNone(log)
        self.assertEqual(log.new_values.get("name"), "Kewangan")

    def test_model_tidak_diaudit_tiada_log(self):
        # DepartmentManager bukan dalam AUDITED_MODELS.
        DepartmentManager.objects.create(department=self.jabatan, manager=self.manager)
        self.assertFalse(AuditLog.objects.filter(model_name="Manager Jabatan").exists())

    def test_snapshot_tukar_decimal_kepada_teks(self):
        pekerja = buat_pekerja()
        data = snapshot(pekerja)
        # Snapshot ialah pautan langsung kepada pepijat return yang hilang.
        self.assertIsNotNone(data)
        self.assertEqual(D(data["basic_salary"]), D("3000"))
        self.assertNotIn("id", data)


class PaparanAuditTests(AsasGovernanceTests):
    def setUp(self):
        super().setUp()
        self.pekerja = buat_pekerja()
        AuditLog.objects.create(
            user=self.hr, action="create", model_name="Pekerja",
            description="Cipta pekerja ujian pertama", ip_address="127.0.0.1")
        AuditLog.objects.create(
            user=self.hr, action="delete", model_name="Payroll",
            description="Padam payroll lain")

    def test_tanpa_log_masuk_dihantar_ke_login(self):
        response = self.client.get(reverse("governance:audit_list"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response["Location"])

    def test_bukan_hr_tidak_boleh_lihat_audit(self):
        self.client.force_login(self.manager)
        response = self.client.get(reverse("governance:audit_list"))
        # Middleware RBAC hantar bukan HR ke portal sebelum view berjalan.
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/ess/")

    def test_hr_lihat_audit(self):
        self.client.force_login(self.hr)
        response = self.client.get(reverse("governance:audit_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Cipta pekerja ujian pertama")

    def test_tapis_ikut_tindakan(self):
        self.client.force_login(self.hr)
        response = self.client.get(reverse("governance:audit_list"), {"action": "delete"})
        self.assertContains(response, "Padam payroll lain")
        self.assertNotContains(response, "Cipta pekerja ujian pertama")

    def test_tapis_ikut_model(self):
        self.client.force_login(self.hr)
        response = self.client.get(reverse("governance:audit_list"), {"model": "Payroll"})
        self.assertContains(response, "Padam payroll lain")
        self.assertNotContains(response, "Cipta pekerja ujian pertama")

    def test_tapis_ikut_carian_keterangan(self):
        self.client.force_login(self.hr)
        response = self.client.get(reverse("governance:audit_list"), {"q": "ujian pertama"})
        self.assertContains(response, "Cipta pekerja ujian pertama")
        self.assertNotContains(response, "Padam payroll lain")


class KonteksAuditMiddlewareTests(AsasGovernanceTests):
    def test_middleware_tetapkan_dan_padam_request(self):
        dilihat = []

        def get_response(request):
            dilihat.append(get_current_request())
            from django.http import HttpResponse
            return HttpResponse("ok")

        middleware = AuditContextMiddleware(get_response)
        from django.test import RequestFactory
        req = RequestFactory().get("/")
        req.user = self.hr
        middleware(req)
        self.assertIs(dilihat[0], req)
        self.assertIsNone(get_current_request())

    def test_log_dari_permohonan_simpan_pengguna_dan_ip(self):
        # Cipta pekerja dalam konteks request: log mesti simpan pengguna dan IP.
        from django.http import HttpResponse
        from django.test import RequestFactory

        def get_response(request):
            buat_pekerja(emp_no="GOV-99")
            return HttpResponse("ok")

        middleware = AuditContextMiddleware(get_response)
        req = RequestFactory().get("/", REMOTE_ADDR="203.0.113.7")
        req.user = self.hr
        middleware(req)
        log = AuditLog.objects.filter(
            model_name="Employee", action="create").get(
                new_values__emp_no="GOV-99")
        self.assertEqual(log.user, self.hr)
        self.assertEqual(str(log.ip_address), "203.0.113.7")
        self.assertEqual(log.new_values.get("first_name"), "Siti")
