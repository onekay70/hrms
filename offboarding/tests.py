"""Ujian offboarding: templat, kes, tugasan, pembatalan dan tugasan pekerja sendiri."""

from datetime import date, timedelta
from decimal import Decimal as D

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from core.models import Employee
from ess.models import EmployeeProfile
from .forms import OffboardingCaseForm
from .models import OffboardingCase, OffboardingTask, OffboardingTaskTemplate


def buat_pekerja(emp_no="OFF-1", nama="Siti", **ubah):
    data = dict(emp_no=emp_no, first_name=nama, last_name="Aminah",
                email=f"{emp_no.lower()}@contoh.my", job_title="Kerani",
                hire_date=date(2021, 1, 1), basic_salary=D("2600"))
    data.update(ubah)
    return Employee.objects.create(**data)


def buat_templat(tajuk, **ubah):
    data = dict(title=tajuk)
    data.update(ubah)
    return OffboardingTaskTemplate.objects.create(**data)


def buat_kes(pekerja, **ubah):
    data = dict(employee=pekerja, notice_date=date(2026, 3, 1), last_working_day=date(2026, 3, 31))
    data.update(ubah)
    return OffboardingCase.objects.create(**data)


class AsasOffboardingTests(TestCase):
    def setUp(self):
        # Migrasi cipta 10 tugasan templat aktif. Padam supaya kiraan tepat.
        OffboardingTaskTemplate.objects.all().delete()
        self.hr = User.objects.create_superuser(username="hr", email="hr@contoh.my", password="rahsia123")
        self.pekerja = buat_pekerja()
        self.user_pekerja = User.objects.create_user(username="siti", password="rahsia123")
        EmployeeProfile.objects.create(user=self.user_pekerja, employee=self.pekerja)
        self.lain = buat_pekerja(emp_no="OFF-2", nama="Ali")
        self.user_lain = User.objects.create_user(username="ali", password="rahsia123")
        EmployeeProfile.objects.create(user=self.user_lain, employee=self.lain)


class KiraanKesTests(AsasOffboardingTests):
    def test_kemajuan_kes(self):
        kes = buat_kes(self.pekerja)
        OffboardingTask.objects.create(case=kes, title="A", status="completed")
        OffboardingTask.objects.create(case=kes, title="B")
        self.assertEqual(kes.total_tasks, 2)
        self.assertEqual(kes.completed_tasks, 1)
        self.assertEqual(kes.progress, 50)

    def test_kes_tanpa_tugasan_kemajuan_sifar(self):
        kes = buat_kes(self.pekerja)
        self.assertEqual(kes.progress, 0)

    def test_kadar_harian_dan_bayaran_cuti_tidak_digunakan(self):
        # Gaji RM2600 / 26 = RM100 sehari. Kelayakan cuti 16 hari (lebih 5 tahun), tiada cuti diluluskan.
        pekerja = buat_pekerja(emp_no="OFF-9", hire_date=date(2020, 1, 1))
        kes = buat_kes(pekerja)
        self.assertEqual(kes.estimated_daily_rate, D("100.00"))
        self.assertEqual(kes.unused_annual_leave, 16)
        self.assertEqual(kes.estimated_leave_encashment, D("1600.00"))

    def test_bayaran_cuti_sifar_apabila_baki_cut_tiada(self):
        # annual_leave_override=0 -> baki 0, bayaran 0 (tidak negatif).
        pekerja = buat_pekerja(emp_no="OFF-8", annual_leave_override=0)
        kes = buat_kes(pekerja)
        self.assertEqual(kes.unused_annual_leave, 0)
        self.assertEqual(kes.estimated_leave_encashment, D("0.00"))


class BorangKesTests(AsasOffboardingTests):
    def test_hari_terakhir_sebelum_notis_ditolak(self):
        form = OffboardingCaseForm(data={
            "employee": self.pekerja.pk, "reason": "resignation",
            "notice_date": "2026-03-31", "last_working_day": "2026-03-01", "notes": "",
        })
        self.assertFalse(form.is_valid())
        self.assertIn("Hari terakhir tidak boleh lebih awal", str(form.errors))

    def test_hanya_pekerja_aktif_boleh_dipilih(self):
        form = OffboardingCaseForm()
        pilihan = list(form.fields["employee"].queryset)
        self.assertIn(self.pekerja, pilihan)
        berhenti = buat_pekerja(emp_no="OFF-7", status="resigned")
        self.assertNotIn(berhenti, pilihan)


class AksesOffboardingTests(AsasOffboardingTests):
    def test_tanpa_log_masuk_dihantar_ke_login(self):
        response = self.client.get(reverse("offboarding:offboarding_list"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response["Location"])

    def test_bukan_hr_tidak_boleh_lihat_senarai_kes(self):
        self.client.force_login(self.user_pekerja)
        response = self.client.get(reverse("offboarding:offboarding_list"))
        self.assertIn(response.status_code, (302, 403))
        if response.status_code == 302:
            self.assertEqual(response["Location"], "/ess/")

    def test_hr_boleh_tapis_status(self):
        buat_kes(self.pekerja)
        buat_kes(self.lain, status="completed")
        self.client.force_login(self.hr)
        response = self.client.get(reverse("offboarding:offboarding_list"))
        self.assertEqual(len(list(response.context["cases"])), 2)
        response = self.client.get(reverse("offboarding:offboarding_list"), {"status": "completed"})
        self.assertEqual(len(list(response.context["cases"])), 1)

    def test_hr_tambah_dan_padam_tugasan_templat(self):
        self.client.force_login(self.hr)
        response = self.client.post(reverse("offboarding:template_list"), {
            "title": "Serah Aset", "description": "", "category": "asset",
            "assigned_role": "employee", "due_days_before_last_day": "2", "order": "1", "active": "on",
        })
        self.assertRedirects(response, reverse("offboarding:template_list"))
        templat = OffboardingTaskTemplate.objects.get(title="Serah Aset")
        self.assertEqual(templat.title, "Serah Aset")
        self.client.post(reverse("offboarding:template_delete", args=[templat.pk]))
        self.assertEqual(OffboardingTaskTemplate.objects.count(), 0)

    def test_hr_simpan_not_exit_interview(self):
        kes = buat_kes(self.pekerja)
        self.client.force_login(self.hr)
        self.client.post(reverse("offboarding:offboarding_detail", args=[kes.pk]), {
            "save_interview": "1", "exit_interview_notes": "Sebab keluarga.", "rehire_eligible": "",
        })
        kes.refresh_from_db()
        self.assertEqual(kes.exit_interview_notes, "Sebab keluarga.")
        self.assertFalse(kes.rehire_eligible)


class CiptaKesTests(AsasOffboardingTests):
    def _pos_cipta(self, **ubah):
        data = {"employee": self.pekerja.pk, "reason": "resignation",
                "notice_date": "2026-03-01", "last_working_day": "2026-03-31", "notes": ""}
        data.update(ubah)
        return self.client.post(reverse("offboarding:offboarding_create"), data)

    def test_cipta_kes_jana_tugasan_daripada_templat_aktif_tarikh_betul(self):
        buat_templat("Serah Laptop", assigned_role="employee", due_days_before_last_day=2, order=1, active=True)
        buat_templat("Nyahaktif Akaun", category="it", assigned_role="it", due_days_before_last_day=0, order=2, active=True)
        buat_templat("Tugasan Lama", order=3, active=False)
        self.client.force_login(self.hr)
        response = self._pos_cipta()
        kes = OffboardingCase.objects.get()
        self.assertRedirects(response, reverse("offboarding:offboarding_detail", args=[kes.pk]))
        self.assertEqual(kes.created_by, self.hr)
        self.assertEqual(kes.total_tasks, 2)
        pertama = kes.tasks.order_by("order").first()
        self.assertEqual(pertama.title, "Serah Laptop")
        self.assertEqual(pertama.due_date, date(2026, 3, 31) - timedelta(days=2))
        self.assertFalse(kes.tasks.filter(title="Tugasan Lama").exists())

    def test_cipta_dengan_tarikh_salah_tidak_dicipta(self):
        self.client.force_login(self.hr)
        self._pos_cipta(notice_date="2026-03-31", last_working_day="2026-03-01")
        self.assertEqual(OffboardingCase.objects.count(), 0)

    def test_bukan_hr_tidak_boleh_cipta_kes(self):
        self.client.force_login(self.user_pekerja)
        self._pos_cipta()
        self.assertEqual(OffboardingCase.objects.count(), 0)

    def test_hr_tambah_tugasan_kepada_kes(self):
        kes = buat_kes(self.pekerja)
        self.client.force_login(self.hr)
        self.client.post(reverse("offboarding:offboarding_detail", args=[kes.pk]), {
            "add_task": "1", "title": "Serah Kunci", "description": "",
            "category": "asset", "assigned_role": "employee", "due_date": "2026-03-30",
        })
        self.assertEqual(kes.tasks.get().title, "Serah Kunci")


class SelesaiDanBatalTests(AsasOffboardingTests):
    def setUp(self):
        super().setUp()
        self.kes = buat_kes(self.pekerja)
        self.t1 = OffboardingTask.objects.create(case=self.kes, title="Satu")
        self.t2 = OffboardingTask.objects.create(case=self.kes, title="Dua")

    def test_semua_selesai_kes_completed_dan_pekerja_resigned(self):
        self.client.force_login(self.hr)
        self.client.post(reverse("offboarding:task_toggle", args=[self.t1.pk]))
        self.client.post(reverse("offboarding:task_toggle", args=[self.t2.pk]))
        self.kes.refresh_from_db()
        self.assertEqual(self.kes.status, "completed")
        self.assertIsNotNone(self.kes.completed_at)
        self.pekerja.refresh_from_db()
        self.assertEqual(self.pekerja.status, "resigned")

    def test_tukar_balik_belum_selesai_kembalikan_status_pekerja_tidak_berubah(self):
        self.client.force_login(self.hr)
        self.client.post(reverse("offboarding:task_toggle", args=[self.t1.pk]))
        self.client.post(reverse("offboarding:task_toggle", args=[self.t2.pk]))
        self.client.post(reverse("offboarding:task_toggle", args=[self.t1.pk]))
        self.kes.refresh_from_db()
        self.assertEqual(self.kes.status, "in_progress")
        self.assertIsNone(self.kes.completed_at)
        # refresh_case_status tidak kembalikan status pekerja (tiada kod untuk itu).
        self.pekerja.refresh_from_db()
        self.assertEqual(self.pekerja.status, "resigned")

    def test_batal_kes(self):
        self.client.force_login(self.hr)
        response = self.client.post(reverse("offboarding:offboarding_cancel", args=[self.kes.pk]))
        self.assertRedirects(response, reverse("offboarding:offboarding_detail", args=[self.kes.pk]))
        self.kes.refresh_from_db()
        self.assertEqual(self.kes.status, "cancelled")
        self.pekerja.refresh_from_db()
        self.assertEqual(self.pekerja.status, "active")

    def test_batal_get_tidak_ubah_status(self):
        self.client.force_login(self.hr)
        self.client.get(reverse("offboarding:offboarding_cancel", args=[self.kes.pk]))
        self.kes.refresh_from_db()
        self.assertEqual(self.kes.status, "in_progress")

    def test_toggle_untuk_kes_dibatalkan_tidak_hidupkan_semula(self):
        self.client.force_login(self.hr)
        self.client.post(reverse("offboarding:offboarding_cancel", args=[self.kes.pk]))
        self.client.post(reverse("offboarding:task_toggle", args=[self.t1.pk]))
        self.client.post(reverse("offboarding:task_toggle", args=[self.t2.pk]))
        self.kes.refresh_from_db()
        self.assertEqual(self.kes.status, "cancelled")

    def test_bukan_hr_tidak_boleh_toggle_atau_batal(self):
        self.client.force_login(self.user_pekerja)
        self.client.post(reverse("offboarding:task_toggle", args=[self.t1.pk]))
        self.client.post(reverse("offboarding:offboarding_cancel", args=[self.kes.pk]))
        self.t1.refresh_from_db()
        self.kes.refresh_from_db()
        self.assertEqual(self.t1.status, "pending")
        self.assertEqual(self.kes.status, "in_progress")


class TugasanSendiriTests(AsasOffboardingTests):
    def setUp(self):
        super().setUp()
        self.kes = buat_kes(self.pekerja)
        self.tugasan_pekerja = OffboardingTask.objects.create(
            case=self.kes, title="Serah Laptop", assigned_role="employee")
        self.tugasan_hr = OffboardingTask.objects.create(
            case=self.kes, title="Nyahaktif Akaun", category="it", assigned_role="hr")
        self.kes_lain = buat_kes(self.lain)
        self.tugasan_lain = OffboardingTask.objects.create(
            case=self.kes_lain, title="Tugasan Orang Lain", assigned_role="employee")

    def test_pekerja_selesaikan_tugasan_employee_sendiri(self):
        self.client.force_login(self.user_pekerja)
        response = self.client.post(reverse("offboarding:my_task_complete", args=[self.tugasan_pekerja.pk]))
        self.assertRedirects(response, reverse("offboarding:my_offboarding"))
        self.tugasan_pekerja.refresh_from_db()
        self.assertEqual(self.tugasan_pekerja.status, "completed")
        self.assertEqual(self.tugasan_pekerja.completed_by, self.user_pekerja)

    def test_pekerja_tidak_boleh_selesaikan_tugasan_hr(self):
        self.client.force_login(self.user_pekerja)
        response = self.client.post(reverse("offboarding:my_task_complete", args=[self.tugasan_hr.pk]))
        self.assertEqual(response.status_code, 403)

    def test_pekerja_tidak_boleh_selesaikan_tugasan_orang_lain(self):
        self.client.force_login(self.user_pekerja)
        response = self.client.post(reverse("offboarding:my_task_complete", args=[self.tugasan_lain.pk]))
        self.assertEqual(response.status_code, 404)

    def test_selesaikan_semua_tugasan_kes_completed_dan_pekerja_resigned(self):
        self.kes.tasks.all().delete()
        tugasan = OffboardingTask.objects.create(case=self.kes, title="Serah Laptop", assigned_role="employee")
        self.client.force_login(self.user_pekerja)
        self.client.post(reverse("offboarding:my_task_complete", args=[tugasan.pk]))
        self.kes.refresh_from_db()
        self.assertEqual(self.kes.status, "completed")
        self.pekerja.refresh_from_db()
        self.assertEqual(self.pekerja.status, "resigned")

    def test_my_tunjuk_kes_terkini_sendiri_kecuali_dibatalkan(self):
        buat_kes(self.pekerja, last_working_day=date(2026, 4, 15))
        buat_kes(self.pekerja, last_working_day=date(2026, 5, 1), status="cancelled")
        self.client.force_login(self.user_pekerja)
        response = self.client.get(reverse("offboarding:my_offboarding"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["case"].last_working_day, date(2026, 4, 15))

    def test_my_tanpa_profil_tunjuk_belum_dipautkan(self):
        user_tiada_profil = User.objects.create_user(username="tiadaprofil", password="rahsia123")
        self.client.force_login(user_tiada_profil)
        response = self.client.get(reverse("offboarding:my_offboarding"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "belum dipautkan")

    def test_my_task_complete_tanpa_profil_403(self):
        user_tiada_profil = User.objects.create_user(username="tiadaprofil2", password="rahsia123")
        self.client.force_login(user_tiada_profil)
        response = self.client.post(reverse("offboarding:my_task_complete", args=[self.tugasan_pekerja.pk]))
        self.assertEqual(response.status_code, 403)
