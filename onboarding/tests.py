"""Ujian onboarding: templat, kes, tugasan, toggel HR dan tugasan pekerja sendiri."""

from datetime import date, timedelta
from decimal import Decimal as D

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from core.models import Employee
from ess.models import EmployeeProfile
from .models import OnboardingCase, OnboardingTask, OnboardingTemplate, OnboardingTaskTemplate


def buat_pekerja(emp_no="ONB-1", nama="Siti", **ubah):
    data = dict(emp_no=emp_no, first_name=nama, last_name="Aminah",
                email=f"{emp_no.lower()}@contoh.my", job_title="Kerani",
                hire_date=date(2026, 1, 1), basic_salary=D("3000"))
    data.update(ubah)
    return Employee.objects.create(**data)


def buat_templat(nama="Umum", **ubah):
    data = dict(name=nama)
    data.update(ubah)
    return OnboardingTemplate.objects.create(**data)


def buat_tugasan_templat(template, tajuk, **ubah):
    data = dict(template=template, title=tajuk)
    data.update(ubah)
    return OnboardingTaskTemplate.objects.create(**data)


def buat_kes(pekerja, **ubah):
    data = dict(employee=pekerja, start_date=date(2026, 1, 5))
    data.update(ubah)
    return OnboardingCase.objects.create(**data)


class AsasOnboardingTests(TestCase):
    def setUp(self):
        self.hr = User.objects.create_superuser(username="hr", email="hr@contoh.my", password="rahsia123")
        self.pekerja = buat_pekerja()
        self.user_pekerja = User.objects.create_user(username="siti", password="rahsia123")
        EmployeeProfile.objects.create(user=self.user_pekerja, employee=self.pekerja)
        self.lain = buat_pekerja(emp_no="ONB-2", nama="Ali")
        self.user_lain = User.objects.create_user(username="ali", password="rahsia123")
        EmployeeProfile.objects.create(user=self.user_lain, employee=self.lain)


class KemajuanKesTests(AsasOnboardingTests):
    def test_kes_tanpa_tugasan_kemajuan_sifar(self):
        kes = buat_kes(self.pekerja)
        self.assertEqual(kes.total_tasks, 0)
        self.assertEqual(kes.completed_tasks, 0)
        self.assertEqual(kes.progress, 0)

    def test_kemajuan_dikira_daripada_tugasan_selesai(self):
        kes = buat_kes(self.pekerja)
        OnboardingTask.objects.create(case=kes, title="A", status="completed")
        OnboardingTask.objects.create(case=kes, title="B")
        OnboardingTask.objects.create(case=kes, title="C")
        OnboardingTask.objects.create(case=kes, title="D")
        self.assertEqual(kes.progress, 25)


class AksesOnboardingTests(AsasOnboardingTests):
    def test_tanpa_log_masuk_dihantar_ke_login(self):
        response = self.client.get(reverse("onboarding:onboarding_list"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response["Location"])

    def test_bukan_hr_tidak_boleh_lihat_senarai_kes(self):
        self.client.force_login(self.user_pekerja)
        response = self.client.get(reverse("onboarding:onboarding_list"))
        self.assertIn(response.status_code, (302, 403))
        if response.status_code == 302:
            self.assertEqual(response["Location"], "/ess/")

    def test_hr_boleh_lihat_senarai_dan_tapis_status(self):
        buat_kes(self.pekerja)
        buat_kes(self.lain, status="completed")
        self.client.force_login(self.hr)
        response = self.client.get(reverse("onboarding:onboarding_list"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(list(response.context["cases"])), 2)
        response = self.client.get(reverse("onboarding:onboarding_list"), {"status": "completed"})
        self.assertEqual(len(list(response.context["cases"])), 1)

    def test_bukan_hr_tidak_boleh_buka_butiran_kes(self):
        kes = buat_kes(self.pekerja)
        self.client.force_login(self.user_pekerja)
        response = self.client.get(reverse("onboarding:onboarding_detail", args=[kes.pk]))
        self.assertIn(response.status_code, (302, 403))

    def test_hr_tambah_tugasan_templat_dan_padam(self):
        templat = buat_templat()
        self.client.force_login(self.hr)
        self.client.post(reverse("onboarding:template_detail", args=[templat.pk]), {
            "title": "Sedia Laptop", "description": "", "category": "it",
            "assigned_role": "it", "due_days": "3", "order": "1",
        })
        tugasan = templat.tasks.get()
        self.assertEqual(tugasan.title, "Sedia Laptop")
        self.client.post(reverse("onboarding:template_task_delete", args=[tugasan.pk]))
        self.assertEqual(templat.tasks.count(), 0)

    def test_hr_cipta_templat_baharu(self):
        self.client.force_login(self.hr)
        response = self.client.post(reverse("onboarding:template_add"), {
            "name": "Kewangan", "job_title": "Akauntan", "department": "",
            "description": "Pasukan kewangan", "active": "on",
        })
        # Migrasi cipta templat "Default Onboarding"; cari mengikut nama.
        templat = OnboardingTemplate.objects.get(name="Kewangan")
        self.assertRedirects(response, reverse("onboarding:template_detail", args=[templat.pk]))


class CiptaKesTests(AsasOnboardingTests):
    def test_cipta_kes_daripada_templat_jana_tugasan_dengan_tarikh_sah(self):
        templat = buat_templat()
        buat_tugasan_templat(templat, "Hantar Dokumen", category="document", assigned_role="employee", due_days=2, order=1)
        buat_tugasan_templat(templat, "Sedia Laptop", category="it", assigned_role="it", due_days=0, order=2)
        self.client.force_login(self.hr)
        response = self.client.post(reverse("onboarding:onboarding_create"), {
            "employee": self.pekerja.pk, "template": templat.pk,
            "start_date": "2026-01-05", "target_completion_date": "2026-01-31", "notes": "",
        })
        kes = OnboardingCase.objects.get()
        self.assertRedirects(response, reverse("onboarding:onboarding_detail", args=[kes.pk]))
        self.assertEqual(kes.created_by, self.hr)
        self.assertEqual(kes.total_tasks, 2)
        tugasan = kes.tasks.order_by("order").first()
        self.assertEqual(tugasan.title, "Hantar Dokumen")
        self.assertEqual(tugasan.due_date, date(2026, 1, 5) + timedelta(days=2))
        self.assertEqual(tugasan.status, "pending")

    def test_cipta_kes_tanpa_templat_tiada_tugasan_dijana(self):
        self.client.force_login(self.hr)
        self.client.post(reverse("onboarding:onboarding_create"), {
            "employee": self.pekerja.pk, "template": "",
            "start_date": "2026-01-05", "target_completion_date": "", "notes": "",
        })
        kes = OnboardingCase.objects.get()
        self.assertEqual(kes.total_tasks, 0)

    def test_bukan_hr_tidak_boleh_cipta_kes(self):
        self.client.force_login(self.user_pekerja)
        self.client.post(reverse("onboarding:onboarding_create"), {
            "employee": self.pekerja.pk, "template": "",
            "start_date": "2026-01-05", "target_completion_date": "", "notes": "",
        })
        self.assertEqual(OnboardingCase.objects.count(), 0)

    def test_hr_tambah_tugasan_kepada_kes(self):
        kes = buat_kes(self.pekerja)
        self.client.force_login(self.hr)
        self.client.post(reverse("onboarding:onboarding_detail", args=[kes.pk]), {
            "add_task": "1", "title": "Tugasan Manual", "description": "",
            "category": "hr", "assigned_role": "hr", "due_date": "2026-01-10", "notes": "",
        })
        self.assertEqual(kes.tasks.get().title, "Tugasan Manual")


class ToggleHrTests(AsasOnboardingTests):
    def setUp(self):
        super().setUp()
        self.kes = buat_kes(self.pekerja)
        self.t1 = OnboardingTask.objects.create(case=self.kes, title="Satu")
        self.t2 = OnboardingTask.objects.create(case=self.kes, title="Dua")

    def test_tanda_selesai_simpan_masa_dan_pengguna(self):
        self.client.force_login(self.hr)
        self.client.post(reverse("onboarding:task_toggle", args=[self.t1.pk]))
        self.t1.refresh_from_db()
        self.assertEqual(self.t1.status, "completed")
        self.assertIsNotNone(self.t1.completed_at)
        self.assertEqual(self.t1.completed_by, self.hr)
        self.kes.refresh_from_db()
        self.assertEqual(self.kes.status, "in_progress")

    def test_semua_selesai_kes_jadi_completed(self):
        self.client.force_login(self.hr)
        self.client.post(reverse("onboarding:task_toggle", args=[self.t1.pk]))
        self.client.post(reverse("onboarding:task_toggle", args=[self.t2.pk]))
        self.kes.refresh_from_db()
        self.assertEqual(self.kes.status, "completed")
        self.assertIsNotNone(self.kes.completed_at)

    def test_tukar_balik_kepada_pending_kembalikan_status_kes(self):
        self.client.force_login(self.hr)
        self.client.post(reverse("onboarding:task_toggle", args=[self.t1.pk]))
        self.client.post(reverse("onboarding:task_toggle", args=[self.t2.pk]))
        self.client.post(reverse("onboarding:task_toggle", args=[self.t1.pk]))
        self.t1.refresh_from_db()
        self.assertEqual(self.t1.status, "pending")
        self.assertIsNone(self.t1.completed_at)
        self.assertIsNone(self.t1.completed_by)
        self.kes.refresh_from_db()
        self.assertEqual(self.kes.status, "in_progress")
        self.assertIsNone(self.kes.completed_at)

    def test_get_tidak_tukar_status(self):
        self.client.force_login(self.hr)
        self.client.get(reverse("onboarding:task_toggle", args=[self.t1.pk]))
        self.t1.refresh_from_db()
        self.assertEqual(self.t1.status, "pending")

    def test_bukan_hr_tidak_boleh_toggle(self):
        self.client.force_login(self.user_pekerja)
        self.client.post(reverse("onboarding:task_toggle", args=[self.t1.pk]))
        self.t1.refresh_from_db()
        self.assertEqual(self.t1.status, "pending")


class TugasanSendiriTests(AsasOnboardingTests):
    def setUp(self):
        super().setUp()
        self.kes = buat_kes(self.pekerja)
        self.tugasan_pekerja = OnboardingTask.objects.create(
            case=self.kes, title="Hantar Kenyataan Bank", assigned_role="employee")
        self.tugasan_hr = OnboardingTask.objects.create(
            case=self.kes, title="Sedia Laptop", assigned_role="hr")
        self.kes_lain = buat_kes(self.lain)
        self.tugasan_lain = OnboardingTask.objects.create(
            case=self.kes_lain, title="Tugasan Orang Lain", assigned_role="employee")

    def test_pekerja_selesaikan_tugasan_employee_sendiri(self):
        self.client.force_login(self.user_pekerja)
        response = self.client.post(reverse("onboarding:my_task_complete", args=[self.tugasan_pekerja.pk]))
        self.assertRedirects(response, reverse("onboarding:my_onboarding"))
        self.tugasan_pekerja.refresh_from_db()
        self.assertEqual(self.tugasan_pekerja.status, "completed")
        self.assertEqual(self.tugasan_pekerja.completed_by, self.user_pekerja)

    def test_pekerja_tidak_boleh_selesaikan_tugasan_hr(self):
        self.client.force_login(self.user_pekerja)
        response = self.client.post(reverse("onboarding:my_task_complete", args=[self.tugasan_hr.pk]))
        self.assertEqual(response.status_code, 403)
        self.tugasan_hr.refresh_from_db()
        self.assertEqual(self.tugasan_hr.status, "pending")

    def test_pekerja_tidak_boleh_selesaikan_tugasan_orang_lain(self):
        self.client.force_login(self.user_pekerja)
        response = self.client.post(reverse("onboarding:my_task_complete", args=[self.tugasan_lain.pk]))
        self.assertEqual(response.status_code, 404)

    def test_selesaikan_semua_tugasan_kes_jadi_completed(self):
        self.kes.tasks.all().delete()
        tugasan = OnboardingTask.objects.create(case=self.kes, title="Satu-satunya", assigned_role="employee")
        self.client.force_login(self.user_pekerja)
        self.client.post(reverse("onboarding:my_task_complete", args=[tugasan.pk]))
        self.kes.refresh_from_db()
        self.assertEqual(self.kes.status, "completed")
        self.assertIsNotNone(self.kes.completed_at)

    def test_my_tunjuk_kes_terkini_sendiri(self):
        buat_kes(self.pekerja, start_date=date(2026, 2, 1))
        self.client.force_login(self.user_pekerja)
        response = self.client.get(reverse("onboarding:my_onboarding"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["case"].start_date, date(2026, 2, 1))

    def test_my_tanpa_profil_tunjuk_belum_dipautkan(self):
        user_tiada_profil = User.objects.create_user(username="tiadaprofil", password="rahsia123")
        self.client.force_login(user_tiada_profil)
        response = self.client.get(reverse("onboarding:my_onboarding"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "belum dipautkan")

    def test_my_task_complete_tanpa_profil_403(self):
        user_tiada_profil = User.objects.create_user(username="tiadaprofil2", password="rahsia123")
        self.client.force_login(user_tiada_profil)
        response = self.client.post(reverse("onboarding:my_task_complete", args=[self.tugasan_pekerja.pk]))
        self.assertEqual(response.status_code, 403)
