"""Ujian portal pekerja (ESS): akses, profil, cuti, claim, slip gaji dan bonus."""

from datetime import date
from decimal import Decimal as D

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from core.models import Claim, ClaimType, Employee, LeaveRequest, Payroll
from .forms import EssClaimForm, EssLeaveForm
from .models import EmployeeProfile


def buat_pekerja(emp_no="ESS-1", **ubah):
    data = dict(
        emp_no=emp_no,
        first_name="Siti",
        last_name="Aminah",
        email=f"{emp_no.lower()}@contoh.my",
        job_title="Kerani",
        hire_date=date(2021, 1, 1),
        basic_salary=D("3000"),
    )
    data.update(ubah)
    return Employee.objects.create(**data)


def buat_pengguna(username="siti", employee=None):
    user = User.objects.create_user(username=username, password="rahsia123", email=f"{username}@contoh.my")
    if employee is not None:
        EmployeeProfile.objects.create(user=user, employee=employee)
    return user


class AksesPortalTests(TestCase):
    def test_tanpa_log_masuk_dihantar_ke_login(self):
        response = self.client.get(reverse("ess:dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response["Location"])

    def test_pengguna_tanpa_profil_nampak_halaman_belum_dipautkan(self):
        self.client.force_login(buat_pengguna())
        response = self.client.get(reverse("ess:dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Akaun anda belum dipautkan")

    def test_pengguna_tanpa_profil_tidak_boleh_buka_slip_gaji(self):
        self.client.force_login(buat_pengguna())
        response = self.client.get(reverse("ess:payslip_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Akaun anda belum dipautkan")


class DashboardPortalTests(TestCase):
    def setUp(self):
        self.pekerja = buat_pekerja()
        self.client.force_login(buat_pengguna(employee=self.pekerja))

    def test_dashboard_tunjuk_nama_dan_jawatan(self):
        response = self.client.get(reverse("ess:dashboard"))
        self.assertContains(response, "Selamat kembali, Siti")
        self.assertContains(response, "Kerani")

    def test_dashboard_hanya_tunjuk_tiga_slip_terkini(self):
        for bulan in range(1, 6):
            Payroll.objects.create(employee=self.pekerja, month=date(2026, bulan, 1), net_pay=D("2500"))
        response = self.client.get(reverse("ess:dashboard"))
        self.assertEqual(len(response.context["payslips"]), 3)
        self.assertEqual(response.context["payslips"][0].month, date(2026, 5, 1))

    def test_dashboard_kira_claim_menunggu(self):
        jenis = ClaimType.objects.create(name="Makan", requires_receipt=False)
        for status in ("pending", "pending", "approved"):
            Claim.objects.create(employee=self.pekerja, claim_type=jenis, claim_date=date(2026, 1, 5),
                                 amount=D("50"), description="Makan", status=status)
        response = self.client.get(reverse("ess:dashboard"))
        self.assertEqual(response.context["pending_claims"], 2)


class PermohonanCutiPortalTests(TestCase):
    def setUp(self):
        self.pekerja = buat_pekerja()
        self.client.force_login(buat_pengguna(employee=self.pekerja))

    def test_hantar_cuti_simpan_untuk_pekerja_sendiri_dan_status_menunggu(self):
        response = self.client.post(reverse("ess:leave_list"), {
            "leave_type": "annual",
            "start_date": "2026-03-02",
            "end_date": "2026-03-04",
            "reason": "Urusan keluarga",
        })
        self.assertRedirects(response, reverse("ess:leave_list"))
        cuti = LeaveRequest.objects.get()
        self.assertEqual(cuti.employee, self.pekerja)
        self.assertEqual(cuti.status, "pending")
        self.assertEqual(cuti.total_days, 3)

    def test_borang_cuti_tolak_tarikh_tamat_lebih_awal(self):
        form = EssLeaveForm(data={
            "leave_type": "annual",
            "start_date": "2026-03-10",
            "end_date": "2026-03-08",
            "reason": "Salah tarikh",
        })
        self.assertFalse(form.is_valid())
        self.assertIn("Tarikh tamat tidak boleh lebih awal", str(form.errors))

    def test_tarikh_salah_tidak_simpan_cuti(self):
        self.client.post(reverse("ess:leave_list"), {
            "leave_type": "annual",
            "start_date": "2026-03-10",
            "end_date": "2026-03-08",
            "reason": "Salah tarikh",
        })
        self.assertEqual(LeaveRequest.objects.count(), 0)

    def test_senarai_cuti_hanya_paparkan_cuti_sendiri(self):
        lain = buat_pekerja(emp_no="ESS-2", first_name="Ali", email="ali@contoh.my")
        LeaveRequest.objects.create(employee=self.pekerja, leave_type="annual",
                                    start_date=date(2026, 4, 1), end_date=date(2026, 4, 2), reason="Sendiri")
        LeaveRequest.objects.create(employee=lain, leave_type="annual",
                                    start_date=date(2026, 4, 1), end_date=date(2026, 4, 2), reason="Orang lain")
        response = self.client.get(reverse("ess:leave_list"))
        cuti = list(response.context["leaves"])
        self.assertEqual(len(cuti), 1)
        self.assertEqual(cuti[0].employee, self.pekerja)
        self.assertEqual(cuti[0].reason, "Sendiri")


class ClaimPortalTests(TestCase):
    def setUp(self):
        self.pekerja = buat_pekerja()
        self.client.force_login(buat_pengguna(employee=self.pekerja))

    def test_hantar_claim_simpan_untuk_pekerja_sendiri(self):
        jenis = ClaimType.objects.create(name="Tambang", requires_receipt=False)
        response = self.client.post(reverse("ess:claim_list"), {
            "claim_type": jenis.pk,
            "claim_date": "2026-02-10",
            "amount": "45.50",
            "description": "Teksi ke klien",
        })
        self.assertRedirects(response, reverse("ess:claim_list"))
        claim = Claim.objects.get()
        self.assertEqual(claim.employee, self.pekerja)
        self.assertEqual(claim.status, "pending")
        self.assertEqual(claim.amount, D("45.50"))

    def test_claim_perlu_resit_tanpa_resit_ditolak(self):
        jenis = ClaimType.objects.create(name="Hotel", requires_receipt=True)
        form = EssClaimForm(data={
            "claim_type": jenis.pk,
            "claim_date": "2026-02-10",
            "amount": "300",
            "description": "Menginap",
        }, employee=self.pekerja)
        self.assertFalse(form.is_valid())
        self.assertIn("Resit diperlukan", str(form.errors))

    def test_had_tahunan_claim_dikira_dari_claim_diluluskan(self):
        jenis = ClaimType.objects.create(name="Perubatan", requires_receipt=False, max_amount_per_year=D("500"))
        Claim.objects.create(employee=self.pekerja, claim_type=jenis, claim_date=date(2026, 1, 10),
                             amount=D("400"), description="Klinik", status="approved")
        form = EssClaimForm(data={
            "claim_type": jenis.pk,
            "claim_date": "2026-06-01",
            "amount": "200",
            "description": "Klinik lagi",
        }, employee=self.pekerja)
        self.assertFalse(form.is_valid())
        self.assertIn("Had tahunan", str(form.errors))

    def test_claim_ditolak_tidak_kurangkan_had_tahunan(self):
        jenis = ClaimType.objects.create(name="Perubatan", requires_receipt=False, max_amount_per_year=D("500"))
        Claim.objects.create(employee=self.pekerja, claim_type=jenis, claim_date=date(2026, 1, 10),
                             amount=D("400"), description="Klinik", status="rejected")
        form = EssClaimForm(data={
            "claim_type": jenis.pk,
            "claim_date": "2026-06-01",
            "amount": "200",
            "description": "Klinik lagi",
        }, employee=self.pekerja)
        self.assertTrue(form.is_valid(), form.errors)

    def test_jenis_claim_tidak_aktif_tidak_dipaparkan(self):
        ClaimType.objects.create(name="Lama", requires_receipt=False, active=False)
        jenis = ClaimType.objects.create(name="Baharu", requires_receipt=False)
        form = EssClaimForm(employee=self.pekerja)
        pilihan = list(form.fields["claim_type"].queryset)
        self.assertIn(jenis, pilihan)
        self.assertNotIn("Lama", [t.name for t in pilihan])


class SlipGajiPortalTests(TestCase):
    def setUp(self):
        self.pekerja = buat_pekerja()
        self.lain = buat_pekerja(emp_no="ESS-2", first_name="Ali", email="ali@contoh.my")
        self.client.force_login(buat_pengguna(employee=self.pekerja))
        self.slip = Payroll.objects.create(employee=self.pekerja, month=date(2026, 1, 1), net_pay=D("2700"))
        self.slip_lain = Payroll.objects.create(employee=self.lain, month=date(2026, 1, 1), net_pay=D("9999"))

    def test_senarai_slip_hanya_slip_sendiri(self):
        response = self.client.get(reverse("ess:payslip_list"))
        self.assertContains(response, "2700.00")
        self.assertNotContains(response, "9999.00")

    def test_butiran_slip_sendiri_boleh_dibuka(self):
        response = self.client.get(reverse("ess:payslip_detail", args=[self.slip.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "2700.00")

    def test_slip_pekerja_lain_pulang_404(self):
        response = self.client.get(reverse("ess:payslip_detail", args=[self.slip_lain.pk]))
        self.assertEqual(response.status_code, 404)

    def test_senarai_bonus_hanya_bonus_sendiri(self):
        from core.models import Bonus

        Bonus.objects.create(employee=self.pekerja, bonus_type="annual", title="Bonus Sendiri",
                             period=date(2026, 1, 1), amount=D("1000"))
        Bonus.objects.create(employee=self.lain, bonus_type="annual", title="Bonus Orang Lain",
                             period=date(2026, 1, 1), amount=D("1000"))
        response = self.client.get(reverse("ess:bonus_list"))
        self.assertContains(response, "Bonus Sendiri")
        self.assertNotContains(response, "Bonus Orang Lain")


class ProfilPortalTests(TestCase):
    def test_profil_papar_maklumat_pekerja(self):
        pekerja = buat_pekerja()
        self.client.force_login(buat_pengguna(employee=pekerja))
        response = self.client.get(reverse("ess:profile"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, pekerja.emp_no)
