"""Ujian laporan HR: kiraan gaji, cuti, claim, bonus, pergerakan pekerja dan eksport CSV."""

from datetime import date
from decimal import Decimal as D

from django.contrib.auth.models import User
from django.test import RequestFactory, TestCase
from django.urls import reverse

from appraisals.models import Appraisal, AppraisalCycle
from core.models import Bonus, Claim, ClaimType, Department, Employee, LeaveRequest, Payroll
from governance.models import AuditLog
from offboarding.models import OffboardingCase
from . import services
from .views import get_year


def buat_pekerja(emp_no="REP-1", nama="Siti", **ubah):
    data = dict(emp_no=emp_no, first_name=nama, last_name="Aminah", email=f"{emp_no.lower()}@contoh.my",
                job_title="Kerani", hire_date=date(2020, 1, 1), basic_salary=D("3000"))
    data.update(ubah)
    return Employee.objects.create(**data)


def buat_slip(employee, bulan=1, tahun=2026, **ubah):
    data = dict(employee=employee, month=date(tahun, bulan, 1), basic_salary=D("3000"), allow=D("0"),
                epf_employer=D("390"), socso_employer=D("52.45"), eis_employer=D("6"), net_pay=D("2600"))
    data.pop("allow")
    data.update(ubah)
    return Payroll.objects.create(**data)


class KiraanAsasTests(TestCase):
    def test_tahun_sah_diambil_dari_query(self):
        request = RequestFactory().get("/reports/?year=2024")
        self.assertEqual(get_year(request), 2024)

    def test_tahun_luar_julat_guna_tahun_semasa(self):
        request = RequestFactory().get("/reports/?year=1999")
        self.assertEqual(get_year(request), date.today().year)

    def test_tahun_bukan_nombor_guna_tahun_semasa(self):
        request = RequestFactory().get("/reports/?year=abc")
        self.assertEqual(get_year(request), date.today().year)

    def test_pekerja_aktif_dan_percubaan_dikira(self):
        buat_pekerja("REP-1")
        buat_pekerja("REP-2", status="probation")
        buat_pekerja("REP-3", status="resigned")
        self.assertEqual(services.active_employees().count(), 2)

    def test_peratus_kiraan_jadi_100_untuk_nilai_tertinggi(self):
        rows = services.with_pct([{"label": "A", "value": 10}, {"label": "B", "value": 5}])
        self.assertEqual([r["pct"] for r in rows], [100, 50])

    def test_peratus_kosong_tidak_bahagi_sifar(self):
        self.assertEqual(services.with_pct([]), [])


class KiraanGajiTests(TestCase):
    def setUp(self):
        self.pekerja = buat_pekerja()
        buat_slip(self.pekerja, bulan=1, allowance=D("200"), bonus=D("100"),
                  epf_employer=D("390"), socso_employer=D("52.45"), eis_employer=D("6"),
                  claim_reimbursement=D("50"), pcb=D("100"), net_pay=D("2800"))
        buat_slip(self.pekerja, bulan=2, basic_salary=D("3000"))

    def test_bulan_tanpa_slip_dilangkau(self):
        rows = services.payroll_monthly(2026)
        self.assertEqual([r["month"] for r in rows], ["2026-01", "2026-02"])

    def test_gaji_kasar_jumlah_basic_elaun_ot_bonus(self):
        rows = services.payroll_monthly(2026)
        self.assertEqual(rows[0]["gross"], D("3300.00"))

    def test_jumlah_kos_majikan_termasuk_caruman_dan_claim(self):
        rows = services.payroll_monthly(2026)
        self.assertEqual(rows[0]["employer"], D("448.45"))
        self.assertEqual(rows[0]["total_cost"], D("3798.45"))

    def test_bilangan_pekerja_sebulan(self):
        self.assertEqual(services.payroll_monthly(2026)[0]["employees"], 1)

    def test_kos_mengikut_jabatan(self):
        jabatan = Department.objects.create(name="Kewangan")
        self.pekerja.department = jabatan
        self.pekerja.save()
        rows = services.payroll_by_department(2026)
        self.assertEqual(rows[0]["label"], "Kewangan")

    def test_kos_pekerja_tanpa_jabatan_dilabel(self):
        rows = services.payroll_by_department(2026)
        self.assertEqual(rows[0]["label"], "Tiada jabatan")


class KiraanCutiClaimBonusTests(TestCase):
    def setUp(self):
        self.pekerja = buat_pekerja()

    def test_cuti_hanya_yang_diluluskan_dan_tahun_dipilih(self):
        LeaveRequest.objects.create(employee=self.pekerja, leave_type="annual",
                                    start_date=date(2026, 3, 2), end_date=date(2026, 3, 4), reason="A", status="approved")
        LeaveRequest.objects.create(employee=self.pekerja, leave_type="annual",
                                    start_date=date(2026, 4, 1), end_date=date(2026, 4, 1), reason="B", status="pending")
        LeaveRequest.objects.create(employee=self.pekerja, leave_type="medical",
                                    start_date=date(2025, 4, 1), end_date=date(2025, 4, 2), reason="C", status="approved")
        rows = services.leave_summary(2026)
        self.assertEqual(rows, [{"label": "Cuti Tahunan", "value": 3, "pct": 100}])

    def test_claim_hanya_diluluskan_dan_dibayar(self):
        jenis = ClaimType.objects.create(name="Tambang", requires_receipt=False)
        for jumlah, status in (("100", "approved"), ("50", "paid"), ("999", "pending"), ("888", "rejected")):
            Claim.objects.create(employee=self.pekerja, claim_type=jenis, claim_date=date(2026, 2, 1),
                                 amount=D(jumlah), description="Ujian", status=status)
        rows = services.claims_summary(2026)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["value"], D("150"))
        self.assertEqual(rows[0]["count"], 2)

    def test_bonus_hanya_diluluskan_dan_dibayar(self):
        for jumlah, status in (("500", "approved"), ("300", "paid"), ("1000", "pending")):
            Bonus.objects.create(employee=self.pekerja, bonus_type="annual", title="Bonus",
                                 period=date(2026, 1, 1), amount=D(jumlah), status=status)
        rows = services.bonus_summary(2026)
        self.assertEqual(rows[0]["value"], D("800"))
        self.assertEqual(rows[0]["count"], 2)


class PergerakanPekerjaTests(TestCase):
    def setUp(self):
        self.tinggal = buat_pekerja("REP-1")
        self.kekal = buat_pekerja("REP-2", nama="Ali")
        self.keluar = OffboardingCase.objects.create(employee=self.tinggal, reason="resignation",
                                                    notice_date=date(2026, 5, 1),
                                                    last_working_day=date(2026, 6, 30))

    def test_headcount_sebelum_hari_terakhir_masih_kira_pekerja(self):
        self.assertEqual(services.headcount_on(date(2026, 6, 1)), 2)

    def test_headcount_selepas_hari_terakhir_buang_pekerja(self):
        self.assertEqual(services.headcount_on(date(2026, 7, 1)), 1)

    def test_kes_dibatalkan_tidak_buang_pekerja(self):
        self.keluar.status = "cancelled"
        self.keluar.save()
        self.assertEqual(services.headcount_on(date(2026, 12, 1)), 2)

    def test_kadar_pusing_guna_purata_headcount(self):
        pulangan = services.turnover(2026)
        self.assertEqual(pulangan["leavers"], 1)
        self.assertEqual(pulangan["start"], 2)
        self.assertEqual(pulangan["end"], 1)
        self.assertEqual(pulangan["average"], 1.5)
        self.assertEqual(pulangan["rate"], 66.7)
        self.assertEqual(pulangan["reasons"][0]["label"], "Peletakan Jawatan")

    def test_pergerakan_bulanan_kira_masuk_dan_keluar(self):
        buat_pekerja("REP-3", nama="Baru", hire_date=date(2026, 3, 1))
        rows = services.movement(2026)
        self.assertEqual(len(rows), date.today().month if date.today().year == 2026 else 12)
        mac = [r for r in rows if r["month"] == "2026-03"][0]
        jun = [r for r in rows if r["month"] == "2026-06"][0]
        self.assertEqual(mac["joiners"], 1)
        self.assertEqual(jun["leavers"], 1)


class RingkasanPenilaianTests(TestCase):
    def test_purata_dan_taburan_gred_penilaian(self):
        kitaran = AppraisalCycle.objects.create(name="Kitaran 2026", start_date=date(2026, 1, 1),
                                                end_date=date(2026, 3, 31), status="closed")
        for i, skor, gred in ((1, "4.50", "Cemerlang"), (2, "3.50", "Memenuhi Jangkaan")):
            pekerja = buat_pekerja(f"REP-{i}", nama=f"P{i}")
            Appraisal.objects.create(cycle=kitaran, employee=pekerja, status="completed",
                                     overall_score=D(skor), rating=gred)
        rows = services.appraisal_summary()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["count"], 2)
        self.assertEqual(rows[0]["average"], 4.0)
        self.assertEqual(rows[0]["distribution"][0]["label"], "Cemerlang")


class EksportDataTests(TestCase):
    def setUp(self):
        self.pekerja = buat_pekerja()
        self.hr = User.objects.create_superuser(username="hr", email="hr@contoh.my", password="rahsia123")

    def test_set_data_pekerja_ada_header_dan_baris(self):
        headers, rows = services.export_dataset("employees", 2026)
        self.assertEqual(headers[0], "No Pekerja")
        self.assertEqual(rows[0][0], "REP-1")

    def test_set_data_gaji_guna_kiraan_bulanan(self):
        buat_slip(self.pekerja)
        headers, rows = services.export_dataset("payroll", 2026)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][0], "2026-01")

    def test_nama_set_data_tidak_dikenali_pulang_none(self):
        self.assertIsNone(services.export_dataset("tiada", 2026))

    def test_eksport_csv_tambah_bom_dan_catat_audit(self):
        self.client.force_login(self.hr)
        response = self.client.get(reverse("reports:export", args=["employees"]) + "?year=2026")
        self.assertEqual(response.status_code, 200)
        self.assertIn("laporan_employees_2026.csv", response["Content-Disposition"])
        isi = response.content.decode("utf-8")
        self.assertTrue(isi.startswith("\ufeff"))
        self.assertIn("No Pekerja", isi)
        log = AuditLog.objects.filter(model_name="Eksport Laporan").get()
        self.assertEqual(log.user, self.hr)

    def test_eksport_set_data_tidak_sah_pulang_404(self):
        self.client.force_login(self.hr)
        response = self.client.get(reverse("reports:export", args=["tiada"]))
        self.assertEqual(response.status_code, 404)
        self.assertFalse(AuditLog.objects.filter(model_name="Eksport Laporan").exists())

    def test_bukan_hr_tidak_boleh_eksport(self):
        user = User.objects.create_user(username="biasa", password="rahsia123")
        self.client.force_login(user)
        response = self.client.get(reverse("reports:export", args=["employees"]))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/ess/")
        self.assertFalse(AuditLog.objects.filter(model_name="Eksport Laporan").exists())


class PaparanLaporanTests(TestCase):
    def setUp(self):
        self.hr = User.objects.create_superuser(username="hr", email="hr@contoh.my", password="rahsia123")
        self.pekerja = buat_pekerja()
        buat_slip(self.pekerja)

    def test_tanpa_log_masuk_dihantar_ke_login(self):
        response = self.client.get(reverse("reports:dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response["Location"])

    def test_bukan_hr_dihantar_ke_portal(self):
        user = User.objects.create_user(username="biasa", password="rahsia123")
        self.client.force_login(user)
        response = self.client.get(reverse("reports:dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/ess/")

    def test_dashboard_papar_jumlah_pekerja_dan_kos(self):
        self.client.force_login(self.hr)
        response = self.client.get(reverse("reports:dashboard") + "?year=2026")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["year"], 2026)
        self.assertEqual(response.context["headcount"], 1)
        self.assertEqual(response.context["total_cost"], D("3448.45"))
        self.assertEqual(response.context["avg_cost"], D("3448.45"))

    def test_dashboard_tanpa_slip_kos_sifar(self):
        self.client.force_login(self.hr)
        response = self.client.get(reverse("reports:dashboard") + "?year=2025")
        self.assertEqual(response.context["total_cost"], 0)
        self.assertEqual(response.context["avg_cost"], 0)
