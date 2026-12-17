"""Ujian aliran kelulusan cuti, claim dan bonus serta kawalan akses dalam core.

Meliputi:
- HR Admin dan Manager Jabatan meluluskan / menolak cuti dan claim.
- HR Admin meluluskan / menolak / menanda dibayar bonus.
- Manager tidak boleh meluluskan pekerja jabatan lain.
- Pengguna tanpa peranan HR atau Manager dihalang oleh middleware RBAC.
- Senarai dan dashboard hanya tunjuk data jabatan yang diurus.
"""

from datetime import date
from decimal import Decimal as D

from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse

from governance.models import DepartmentManager
from .models import Bonus, Claim, ClaimType, Department, Employee, LeaveRequest


def buat_pekerja(emp_no, department=None, **ubah):
    data = dict(
        emp_no=emp_no,
        first_name="Siti",
        last_name="Aminah",
        email=f"{emp_no.lower()}@contoh.my",
        department=department,
        job_title="Kerani",
        hire_date=date(2021, 1, 1),
        status="active",
        basic_salary=D("3000"),
    )
    data.update(ubah)
    return Employee.objects.create(**data)


def buat_pengguna(username, group=None, **ubah):
    user = User.objects.create_user(username=username, password="rahsia123", **ubah)
    if group:
        g, _ = Group.objects.get_or_create(name=group)
        user.groups.add(g)
    return user


class DataAsas(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.jabatan_a = Department.objects.create(name="Kewangan")
        cls.jabatan_b = Department.objects.create(name="Operasi")
        cls.pekerja_a = buat_pekerja("AA-1", cls.jabatan_a)
        cls.pekerja_b = buat_pekerja("BB-1", cls.jabatan_b, first_name="Ali", last_name="Bakar")
        cls.pekerja_tanpa_jabatan = buat_pekerja("CC-1", None, first_name="Chong", last_name="Daud")

        cls.hr = buat_pengguna("hr-ujian", "HR Admin")
        cls.manager_a = buat_pengguna("manager-a", "Manager", first_name="M", last_name="A")
        cls.manager_b = buat_pengguna("manager-b", "Manager", first_name="M", last_name="B")
        DepartmentManager.objects.create(department=cls.jabatan_a, manager=cls.manager_a)
        DepartmentManager.objects.create(department=cls.jabatan_b, manager=cls.manager_b)
        cls.pekerja_biasa = buat_pengguna("pekerja-ujian", "Employee")

    def setUp(self):
        self.cuti_a = LeaveRequest.objects.create(
            employee=self.pekerja_a, leave_type="annual",
            start_date=date(2026, 3, 2), end_date=date(2026, 3, 3), reason="Urusan keluarga",
        )
        self.cuti_b = LeaveRequest.objects.create(
            employee=self.pekerja_b, leave_type="annual",
            start_date=date(2026, 3, 4), end_date=date(2026, 3, 4), reason="Urusan peribadi",
        )
        self.jenis_claim = ClaimType.objects.create(name="Makan", requires_receipt=False)
        self.claim_a = Claim.objects.create(
            employee=self.pekerja_a, claim_type=self.jenis_claim, claim_date=date(2026, 2, 10),
            amount=D("120.50"), description="Makan tengah hari",
        )
        self.claim_b = Claim.objects.create(
            employee=self.pekerja_b, claim_type=self.jenis_claim, claim_date=date(2026, 2, 11),
            amount=D("80.00"), description="Makan malam",
        )
        self.bonus_a = Bonus.objects.create(
            employee=self.pekerja_a, bonus_type="annual", title="Bonus Tahunan",
            period=date(2026, 1, 1), amount=D("500"),
        )


class AliranKelulusanCutiTests(DataAsas):
    def test_hr_lulus_cuti_simpan_status_dan_audit(self):
        self.client.force_login(self.hr)
        response = self.client.post(reverse("leave_approve", args=[self.cuti_a.pk]))
        self.assertRedirects(response, reverse("leave_list"), fetch_redirect_response=False)
        self.cuti_a.refresh_from_db()
        self.assertEqual(self.cuti_a.status, "approved")
        self.assertEqual(self.cuti_a.approved_by, self.hr)
        self.assertIsNotNone(self.cuti_a.approved_at)

    def test_hr_tolak_cuti(self):
        self.client.force_login(self.hr)
        response = self.client.post(reverse("leave_reject", args=[self.cuti_a.pk]))
        self.assertRedirects(response, reverse("leave_list"), fetch_redirect_response=False)
        self.cuti_a.refresh_from_db()
        self.assertEqual(self.cuti_a.status, "rejected")
        self.assertEqual(self.cuti_a.approved_by, self.hr)

    def test_manager_jabatan_sendiri_boleh_lulus_cuti(self):
        self.client.force_login(self.manager_a)
        response = self.client.post(reverse("leave_approve", args=[self.cuti_a.pk]))
        self.assertRedirects(response, reverse("leave_list"), fetch_redirect_response=False)
        self.cuti_a.refresh_from_db()
        self.assertEqual(self.cuti_a.status, "approved")

    def test_manager_jabatan_sendiri_boleh_tolak_cuti(self):
        self.client.force_login(self.manager_a)
        response = self.client.post(reverse("leave_reject", args=[self.cuti_a.pk]))
        self.assertRedirects(response, reverse("leave_list"), fetch_redirect_response=False)
        self.cuti_a.refresh_from_db()
        self.assertEqual(self.cuti_a.status, "rejected")

    def test_manager_jabatan_lain_tidak_boleh_lulus_cuti(self):
        self.client.force_login(self.manager_a)
        response = self.client.post(reverse("leave_approve", args=[self.cuti_b.pk]))
        self.assertEqual(response.status_code, 403)
        self.cuti_b.refresh_from_db()
        self.assertEqual(self.cuti_b.status, "pending")

    def test_manager_jabatan_lain_tidak_boleh_tolak_cuti(self):
        self.client.force_login(self.manager_a)
        response = self.client.post(reverse("leave_reject", args=[self.cuti_b.pk]))
        self.assertEqual(response.status_code, 403)
        self.cuti_b.refresh_from_db()
        self.assertEqual(self.cuti_b.status, "pending")

    def test_manager_tidak_boleh_lulus_pekerja_tanpa_jabatan(self):
        cuti = LeaveRequest.objects.create(
            employee=self.pekerja_tanpa_jabatan, leave_type="annual",
            start_date=date(2026, 3, 9), end_date=date(2026, 3, 9), reason="Urusan",
        )
        self.client.force_login(self.manager_a)
        response = self.client.post(reverse("leave_approve", args=[cuti.pk]))
        self.assertEqual(response.status_code, 403)
        cuti.refresh_from_db()
        self.assertEqual(cuti.status, "pending")

    def test_get_tidak_ubah_status_cuti(self):
        self.client.force_login(self.hr)
        response = self.client.get(reverse("leave_approve", args=[self.cuti_a.pk]))
        self.assertRedirects(response, reverse("leave_list"), fetch_redirect_response=False)
        self.cuti_a.refresh_from_db()
        self.assertEqual(self.cuti_a.status, "pending")
        self.assertIsNone(self.cuti_a.approved_at)

    def test_htmx_lulus_cuti_pulang_jadual_tanpa_redirect(self):
        self.client.force_login(self.hr)
        response = self.client.post(
            reverse("leave_approve", args=[self.cuti_a.pk]), HTTP_HX_REQUEST="true"
        )
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "core/partials/leave_table.html")
        self.cuti_a.refresh_from_db()
        self.assertEqual(self.cuti_a.status, "approved")

    def test_pekerja_biasa_tidak_boleh_lulus_cuti(self):
        self.client.force_login(self.pekerja_biasa)
        response = self.client.post(reverse("leave_approve", args=[self.cuti_a.pk]))
        self.assertRedirects(response, "/ess/", fetch_redirect_response=False)
        self.cuti_a.refresh_from_db()
        self.assertEqual(self.cuti_a.status, "pending")

    def test_tanpa_log_masuk_dihantar_ke_login(self):
        response = self.client.post(reverse("leave_approve", args=[self.cuti_a.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response["Location"])
        self.cuti_a.refresh_from_db()
        self.assertEqual(self.cuti_a.status, "pending")

    def test_hr_boleh_hantar_cuti_baharu(self):
        self.client.force_login(self.hr)
        response = self.client.post(reverse("leave_add"), {
            "employee": self.pekerja_a.pk,
            "leave_type": "annual",
            "start_date": "2026-04-01",
            "end_date": "2026-04-02",
            "reason": "Cuti tahunan",
        })
        self.assertRedirects(response, reverse("leave_list"), fetch_redirect_response=False)
        cuti = LeaveRequest.objects.get(start_date=date(2026, 4, 1))
        self.assertEqual(cuti.status, "pending")
        self.assertEqual(cuti.total_days, 2)

    def test_borang_cuti_tolak_tarikh_tamat_lebih_awal(self):
        self.client.force_login(self.hr)
        jumlah_asal = LeaveRequest.objects.count()
        response = self.client.post(reverse("leave_add"), {
            "employee": self.pekerja_a.pk,
            "leave_type": "annual",
            "start_date": "2026-04-05",
            "end_date": "2026-04-01",
            "reason": "Tarikh salah",
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Tarikh tamat tidak boleh lebih awal")
        self.assertEqual(LeaveRequest.objects.count(), jumlah_asal)

    def test_manager_tidak_boleh_hantar_cuti_melalui_borang_hr(self):
        self.client.force_login(self.manager_a)
        jumlah_asal = LeaveRequest.objects.count()
        response = self.client.post(reverse("leave_add"), {
            "employee": self.pekerja_a.pk,
            "leave_type": "annual",
            "start_date": "2026-04-01",
            "end_date": "2026-04-02",
            "reason": "Cuti",
        })
        self.assertEqual(response.status_code, 403)
        self.assertEqual(LeaveRequest.objects.count(), jumlah_asal)


class AliranKelulusanClaimTests(DataAsas):
    def test_hr_lulus_claim_simpan_status_dan_audit(self):
        self.client.force_login(self.hr)
        response = self.client.post(reverse("claim_approve", args=[self.claim_a.pk]))
        self.assertRedirects(response, reverse("claim_list"), fetch_redirect_response=False)
        self.claim_a.refresh_from_db()
        self.assertEqual(self.claim_a.status, "approved")
        self.assertEqual(self.claim_a.reviewed_by, self.hr)
        self.assertIsNotNone(self.claim_a.reviewed_at)

    def test_hr_tolak_claim(self):
        self.client.force_login(self.hr)
        response = self.client.post(reverse("claim_reject", args=[self.claim_a.pk]))
        self.assertRedirects(response, reverse("claim_list"), fetch_redirect_response=False)
        self.claim_a.refresh_from_db()
        self.assertEqual(self.claim_a.status, "rejected")

    def test_hr_tanda_claim_dibayar(self):
        self.client.force_login(self.hr)
        response = self.client.post(reverse("claim_mark_paid", args=[self.claim_a.pk]))
        self.assertRedirects(response, reverse("claim_list"), fetch_redirect_response=False)
        self.claim_a.refresh_from_db()
        self.assertEqual(self.claim_a.status, "paid")

    def test_manager_jabatan_sendiri_boleh_lulus_claim(self):
        self.client.force_login(self.manager_a)
        response = self.client.post(reverse("claim_approve", args=[self.claim_a.pk]))
        self.assertRedirects(response, reverse("claim_list"), fetch_redirect_response=False)
        self.claim_a.refresh_from_db()
        self.assertEqual(self.claim_a.status, "approved")
        self.assertEqual(self.claim_a.reviewed_by, self.manager_a)

    def test_manager_jabatan_sendiri_boleh_tolak_claim(self):
        self.client.force_login(self.manager_a)
        response = self.client.post(reverse("claim_reject", args=[self.claim_a.pk]))
        self.assertRedirects(response, reverse("claim_list"), fetch_redirect_response=False)
        self.claim_a.refresh_from_db()
        self.assertEqual(self.claim_a.status, "rejected")

    def test_manager_jabatan_lain_tidak_boleh_lulus_claim(self):
        self.client.force_login(self.manager_a)
        response = self.client.post(reverse("claim_approve", args=[self.claim_b.pk]))
        self.assertEqual(response.status_code, 403)
        self.claim_b.refresh_from_db()
        self.assertEqual(self.claim_b.status, "pending")

    def test_manager_tidak_boleh_tanda_claim_dibayar(self):
        self.client.force_login(self.manager_a)
        response = self.client.post(reverse("claim_mark_paid", args=[self.claim_a.pk]))
        self.assertEqual(response.status_code, 403)
        self.claim_a.refresh_from_db()
        self.assertEqual(self.claim_a.status, "pending")

    def test_get_tidak_ubah_status_claim(self):
        self.client.force_login(self.hr)
        response = self.client.get(reverse("claim_approve", args=[self.claim_a.pk]))
        self.assertRedirects(response, reverse("claim_list"), fetch_redirect_response=False)
        self.claim_a.refresh_from_db()
        self.assertEqual(self.claim_a.status, "pending")

    def test_htmx_lulus_claim_pulang_jadual_tanpa_redirect(self):
        self.client.force_login(self.hr)
        response = self.client.post(
            reverse("claim_approve", args=[self.claim_a.pk]), HTTP_HX_REQUEST="true"
        )
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "core/partials/claim_table.html")

    def test_pekerja_biasa_tidak_boleh_lulus_claim(self):
        self.client.force_login(self.pekerja_biasa)
        response = self.client.post(reverse("claim_approve", args=[self.claim_a.pk]))
        self.assertRedirects(response, "/ess/", fetch_redirect_response=False)
        self.claim_a.refresh_from_db()
        self.assertEqual(self.claim_a.status, "pending")

    def test_hr_boleh_hantar_claim_baharu(self):
        self.client.force_login(self.hr)
        response = self.client.post(reverse("claim_add"), {
            "employee": self.pekerja_a.pk,
            "claim_type": self.jenis_claim.pk,
            "claim_date": "2026-02-15",
            "amount": "45.00",
            "description": "Parkir",
        })
        self.assertRedirects(response, reverse("claim_list"), fetch_redirect_response=False)
        claim = Claim.objects.get(description="Parkir")
        self.assertEqual(claim.status, "pending")
        self.assertEqual(claim.amount, D("45.00"))

    def test_borang_claim_wajib_resit_jika_jenis_perlukan_resit(self):
        jenis = ClaimType.objects.create(name="Perubatan", requires_receipt=True)
        self.client.force_login(self.hr)
        jumlah_asal = Claim.objects.count()
        response = self.client.post(reverse("claim_add"), {
            "employee": self.pekerja_a.pk,
            "claim_type": jenis.pk,
            "claim_date": "2026-02-15",
            "amount": "60.00",
            "description": "Klinik",
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Resit diperlukan")
        self.assertEqual(Claim.objects.count(), jumlah_asal)


class AliranKelulusanBonusTests(DataAsas):
    def test_hr_lulus_bonus_simpan_status_dan_audit(self):
        self.client.force_login(self.hr)
        response = self.client.post(reverse("bonus_approve", args=[self.bonus_a.pk]))
        self.assertRedirects(response, reverse("bonus_list"), fetch_redirect_response=False)
        self.bonus_a.refresh_from_db()
        self.assertEqual(self.bonus_a.status, "approved")
        self.assertEqual(self.bonus_a.reviewed_by, self.hr)
        self.assertIsNotNone(self.bonus_a.reviewed_at)

    def test_hr_tolak_bonus(self):
        self.client.force_login(self.hr)
        response = self.client.post(reverse("bonus_reject", args=[self.bonus_a.pk]))
        self.assertRedirects(response, reverse("bonus_list"), fetch_redirect_response=False)
        self.bonus_a.refresh_from_db()
        self.assertEqual(self.bonus_a.status, "rejected")

    def test_hr_tanda_bonus_dibayar(self):
        self.client.force_login(self.hr)
        response = self.client.post(reverse("bonus_mark_paid", args=[self.bonus_a.pk]))
        self.assertRedirects(response, reverse("bonus_list"), fetch_redirect_response=False)
        self.bonus_a.refresh_from_db()
        self.assertEqual(self.bonus_a.status, "paid")

    def test_superuser_boleh_lulus_bonus_tanpa_kumpulan(self):
        superuser = User.objects.create_superuser(username="root-ujian", password="rahsia123")
        self.client.force_login(superuser)
        response = self.client.post(reverse("bonus_approve", args=[self.bonus_a.pk]))
        self.assertRedirects(response, reverse("bonus_list"), fetch_redirect_response=False)
        self.bonus_a.refresh_from_db()
        self.assertEqual(self.bonus_a.status, "approved")

    def test_manager_tidak_boleh_akses_bonus(self):
        self.client.force_login(self.manager_a)
        for nama_url, pk in (
            ("bonus_list", None),
            ("bonus_approve", self.bonus_a.pk),
            ("bonus_reject", self.bonus_a.pk),
            ("bonus_mark_paid", self.bonus_a.pk),
        ):
            with self.subTest(url=nama_url):
                url = reverse(nama_url) if pk is None else reverse(nama_url, args=[pk])
                response = self.client.post(url) if pk else self.client.get(url)
                self.assertRedirects(response, "/ess/", fetch_redirect_response=False)
        self.bonus_a.refresh_from_db()
        self.assertEqual(self.bonus_a.status, "pending")

    def test_pekerja_biasa_tidak_boleh_akses_bonus(self):
        self.client.force_login(self.pekerja_biasa)
        response = self.client.get(reverse("bonus_list"))
        self.assertRedirects(response, "/ess/", fetch_redirect_response=False)

    def test_get_tidak_ubah_status_bonus(self):
        self.client.force_login(self.hr)
        response = self.client.get(reverse("bonus_approve", args=[self.bonus_a.pk]))
        self.assertRedirects(response, reverse("bonus_list"), fetch_redirect_response=False)
        self.bonus_a.refresh_from_db()
        self.assertEqual(self.bonus_a.status, "pending")

    def test_htmx_lulus_bonus_pulang_jadual_tanpa_redirect(self):
        self.client.force_login(self.hr)
        response = self.client.post(
            reverse("bonus_approve", args=[self.bonus_a.pk]), HTTP_HX_REQUEST="true"
        )
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "core/partials/bonus_table.html")

    def test_hr_boleh_hantar_bonus_baharu(self):
        self.client.force_login(self.hr)
        response = self.client.post(reverse("bonus_add"), {
            "employee": self.pekerja_a.pk,
            "category": "bonus",
            "bonus_type": "performance",
            "title": "Bonus Prestasi",
            "period": "2026-01-01",
            "amount": "300.00",
            "description": "",
        })
        self.assertRedirects(response, reverse("bonus_list"), fetch_redirect_response=False)
        bonus = Bonus.objects.get(title="Bonus Prestasi")
        self.assertEqual(bonus.status, "pending")
        self.assertEqual(bonus.amount, D("300.00"))


class KawalanAksesTests(DataAsas):
    def test_dashboard_manager_kira_jabatan_sendiri_sahaja(self):
        self.client.force_login(self.manager_a)
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total_employees"], 1)
        self.assertEqual(response.context["pending_leaves"], 1)
        self.assertEqual(response.context["pending_claims"], 1)
        self.assertEqual(response.context["pending_bonuses"], 0)

    def test_dashboard_hr_kira_semua_jabatan(self):
        self.client.force_login(self.hr)
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total_employees"], 3)
        self.assertEqual(response.context["pending_leaves"], 2)
        self.assertEqual(response.context["pending_claims"], 2)
        self.assertEqual(response.context["pending_bonuses"], 1)

    def test_senarai_pekerja_manager_hanya_jabatan_sendiri(self):
        self.client.force_login(self.manager_a)
        response = self.client.get(reverse("employee_list"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context["employees"]), [self.pekerja_a])

    def test_senarai_pekerja_hr_nampak_semua(self):
        self.client.force_login(self.hr)
        response = self.client.get(reverse("employee_list"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["employees"].count(), 3)

    def test_senarai_cuti_manager_hanya_jabatan_sendiri(self):
        self.client.force_login(self.manager_a)
        response = self.client.get(reverse("leave_list"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context["leaves"]), [self.cuti_a])

    def test_senarai_cuti_hr_nampak_semua_dan_tapis_status(self):
        self.client.force_login(self.hr)
        response = self.client.get(reverse("leave_list"))
        self.assertEqual(response.context["leaves"].count(), 2)
        self.cuti_a.status = "approved"
        self.cuti_a.save()
        response = self.client.get(reverse("leave_list"), {"status": "approved"})
        self.assertEqual(list(response.context["leaves"]), [self.cuti_a])

    def test_senarai_claim_manager_hanya_jabatan_sendiri(self):
        self.client.force_login(self.manager_a)
        response = self.client.get(reverse("claim_list"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context["claims"]), [self.claim_a])
        self.assertEqual(response.context["total"], D("120.50"))

    def test_senarai_claim_hr_nampak_semua_dan_jumlah(self):
        self.client.force_login(self.hr)
        response = self.client.get(reverse("claim_list"))
        self.assertEqual(response.context["claims"].count(), 2)
        self.assertEqual(response.context["total"], D("200.50"))

    def test_senarai_cuti_pekerja_biasa_dihalang(self):
        self.client.force_login(self.pekerja_biasa)
        response = self.client.get(reverse("leave_list"))
        self.assertRedirects(response, "/ess/", fetch_redirect_response=False)

    def test_senarai_claim_pekerja_biasa_dihalang(self):
        self.client.force_login(self.pekerja_biasa)
        response = self.client.get(reverse("claim_list"))
        self.assertRedirects(response, "/ess/", fetch_redirect_response=False)

    def test_senarai_bonus_pekerja_biasa_dihalang(self):
        self.client.force_login(self.pekerja_biasa)
        response = self.client.get(reverse("bonus_list"))
        self.assertRedirects(response, "/ess/", fetch_redirect_response=False)

    def test_tanpa_log_masuk_semua_senarai_dihantar_ke_login(self):
        for nama_url in ("dashboard", "leave_list", "claim_list", "bonus_list"):
            with self.subTest(url=nama_url):
                response = self.client.get(reverse(nama_url))
                self.assertEqual(response.status_code, 302)
                self.assertIn(reverse("login"), response["Location"])
