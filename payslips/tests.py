"""Ujian slip gaji: PDF, e-mel, kata laluan PDF dan akses paparan."""

from datetime import date
from decimal import Decimal as D

from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from core.models import Employee, Payroll
from hrcommon.utils import employee_email
from statutory.models import CompanyStatutory, EmployeeStatutory
from . import services
from .models import PayslipEmailLog

IMEL_UJIAN = "django.core.mail.backends.locmem.EmailBackend"


def buat_pekerja(emp_no="SLIP-1", email="siti@contoh.my", **ubah):
    data = dict(
        emp_no=emp_no,
        first_name="Siti",
        last_name="Aminah",
        email=email,
        job_title="Kerani",
        hire_date=date(2021, 1, 1),
        basic_salary=D("3000"),
    )
    data.update(ubah)
    return Employee.objects.create(**data)


def buat_slip(employee, bulan=1, **ubah):
    data = dict(
        employee=employee,
        month=date(2026, bulan, 1),
        basic_salary=D("3000"),
        epf_employee=D("330"),
        net_pay=D("2670"),
        status="paid",
    )
    data.update(ubah)
    return Payroll.objects.create(**data)


class KataLaluanSlipTests(TestCase):
    def test_ambil_enam_digit_terakhir_no_kp(self):
        pekerja = buat_pekerja()
        EmployeeStatutory.objects.create(employee=pekerja, ic_no="900101-10-5678")
        self.assertEqual(services.payslip_password(pekerja), "105678")

    def test_no_kp_pendek_tiada_kata_laluan(self):
        pekerja = buat_pekerja()
        EmployeeStatutory.objects.create(employee=pekerja, ic_no="1234")
        self.assertIsNone(services.payslip_password(pekerja))

    def test_tiada_rekod_statutori_tiada_kata_laluan(self):
        self.assertIsNone(services.payslip_password(buat_pekerja()))


class NamaSyarikatTests(TestCase):
    def test_guna_nama_syarikat_dari_statutori(self):
        CompanyStatutory.objects.create(pk=1, company_name="Samara Sdn Bhd")
        self.assertEqual(services.company_name(), "Samara Sdn Bhd")

    def test_nama_lalai_bila_statutori_kosong(self):
        self.assertEqual(services.company_name(), "Syarikat Anda")


class PdfSlipGajiTests(TestCase):
    def setUp(self):
        self.pekerja = buat_pekerja()
        self.slip = buat_slip(self.pekerja)

    def test_pdf_dijana_dan_tanpa_kata_laluan(self):
        data = services.pdf_for(self.slip)
        self.assertTrue(data.startswith(b"%PDF"))
        self.assertNotIn(b"/Encrypt", data)

    def test_pdf_dengan_kata_laluan_disulitkan(self):
        data = services.pdf_for(self.slip, password="105678")
        self.assertTrue(data.startswith(b"%PDF"))
        self.assertIn(b"/Encrypt", data)

    def test_pdf_guna_nama_syarikat(self):
        CompanyStatutory.objects.create(pk=1, company_name="Samara Sdn Bhd")
        self.assertTrue(services.pdf_for(self.slip).startswith(b"%PDF"))


@override_settings(EMAIL_BACKEND=IMEL_UJIAN, DEFAULT_FROM_EMAIL="hrms@contoh.my")
class HantarSlipEmelTests(TestCase):
    def setUp(self):
        self.pekerja = buat_pekerja()
        EmployeeStatutory.objects.create(employee=self.pekerja, ic_no="900101105678")
        self.slip = buat_slip(self.pekerja)

    def test_hantar_slip_berjaya_dan_catat_log(self):
        ok, error = services.send_payslip(self.slip)
        self.assertTrue(ok, error)
        self.assertEqual(error, "")
        self.assertEqual(len(mail.outbox), 1)
        mesej = mail.outbox[0]
        self.assertEqual(mesej.to, ["siti@contoh.my"])
        self.assertIn("Slip Gaji", mesej.subject)
        nama_fail, kandungan, jenis = mesej.attachments[0]
        self.assertTrue(nama_fail.startswith("slip_gaji_2026_01.pdf"))
        self.assertEqual(jenis, "application/pdf")
        self.assertTrue(kandungan.startswith(b"%PDF"))
        log = PayslipEmailLog.objects.get()
        self.assertTrue(log.success)
        self.assertEqual(log.to_email, "siti@contoh.my")

    def test_hantar_tanpa_emel_gagal_dan_catat_sebab(self):
        pekerja = buat_pekerja(emp_no="SLIP-2", email="")
        slip = buat_slip(pekerja, bulan=2)
        ok, error = services.send_payslip(slip)
        self.assertFalse(ok)
        self.assertEqual(error, "Emel pekerja tiada.")
        self.assertEqual(len(mail.outbox), 0)
        log = PayslipEmailLog.objects.get(payroll=slip)
        self.assertFalse(log.success)
        self.assertEqual(log.error, "Emel pekerja tiada.")

    def test_tanpa_no_kp_slip_tidak_dihantar(self):
        pekerja = buat_pekerja(emp_no="SLIP-3")
        slip = buat_slip(pekerja, bulan=3)
        ok, error = services.send_payslip(slip)
        self.assertFalse(ok)
        self.assertIn("No. KP tiada", error)
        self.assertEqual(len(mail.outbox), 0)

    @override_settings(PAYSLIP_EMAIL_PASSWORD_PROTECT=False)
    def test_perlindungan_kata_laluan_boleh_dimatikan(self):
        pekerja = buat_pekerja(emp_no="SLIP-4")
        slip = buat_slip(pekerja, bulan=4)
        ok, error = services.send_payslip(slip)
        self.assertTrue(ok, error)
        self.assertNotIn(b"/Encrypt", mail.outbox[0].attachments[0][1])

    def test_emel_diambil_dari_akaun_pengguna_bila_pekerja_tiada_emel(self):
        from ess.models import EmployeeProfile

        pekerja = buat_pekerja(emp_no="SLIP-5", email="")
        user = User.objects.create_user(username="slip5", password="rahsia123", email="akaun@contoh.my")
        EmployeeProfile.objects.create(user=user, employee=pekerja)
        EmployeeStatutory.objects.create(employee=pekerja, ic_no="900101105678")
        self.assertEqual(employee_email(pekerja), "akaun@contoh.my")
        slip = buat_slip(pekerja, bulan=5)
        ok, error = services.send_payslip(slip)
        self.assertTrue(ok, error)
        self.assertEqual(mail.outbox[0].to, ["akaun@contoh.my"])

    def test_rekod_pengirim_disimpan(self):
        admin = User.objects.create_superuser(username="hr", email="hr@contoh.my", password="rahsia123")
        services.send_payslip(self.slip, sent_by=admin)
        self.assertEqual(PayslipEmailLog.objects.get().sent_by, admin)


class BacaBulanTests(TestCase):
    def test_bulan_sah_diambil_dari_query(self):
        from django.test import RequestFactory

        from .views import parse_month

        request = RequestFactory().get("/payslips/?month=2026-07")
        self.assertEqual(parse_month(request), date(2026, 7, 1))

    def test_bulan_salah_guna_bulan_semasa(self):
        from django.test import RequestFactory

        from .views import parse_month

        today = date.today()
        request = RequestFactory().get("/payslips/?month=abc")
        self.assertEqual(parse_month(request), date(today.year, today.month, 1))


class PaparanSlipGajiTests(TestCase):
    def setUp(self):
        self.pekerja = buat_pekerja()
        self.lain = buat_pekerja(emp_no="SLIP-9", email="ali@contoh.my", first_name="Ali")
        self.slip = buat_slip(self.pekerja)
        self.slip_lain = buat_slip(self.lain)
        self.hr = User.objects.create_superuser(username="hr", email="hr@contoh.my", password="rahsia123")

    def test_senarai_hr_perlukan_log_masuk(self):
        response = self.client.get(reverse("payslips:hr_list"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response["Location"])

    def test_hr_boleh_buka_senarai_bulan(self):
        self.client.force_login(self.hr)
        response = self.client.get(reverse("payslips:hr_list") + "?month=2026-01")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Siti")
        self.assertContains(response, "Ali")

    def test_pekerja_biasa_dihantar_ke_portal(self):
        from ess.models import EmployeeProfile

        user = User.objects.create_user(username="pekerja", password="rahsia123")
        EmployeeProfile.objects.create(user=user, employee=self.pekerja)
        self.client.force_login(user)
        response = self.client.get(reverse("payslips:hr_list"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/ess/")

    def test_payroll_officer_tanpa_kebenaran_halaman_hr_ditolak(self):
        from rbac.models import Role, RolePermission, UserRole

        user = User.objects.create_user(username="officer", password="rahsia123")
        role = Role.objects.create(name="Pegawai Gaji", base_level="hr")
        RolePermission.objects.create(role=role, module="payslips", access="manage")
        UserRole.objects.create(user=user, role=role)
        self.client.force_login(user)
        response = self.client.get(reverse("payslips:hr_list"))
        self.assertEqual(response.status_code, 403)

    def test_pdf_sendiri_boleh_dibuka_oleh_pekerja(self):
        from ess.models import EmployeeProfile

        user = User.objects.create_user(username="siti", password="rahsia123")
        EmployeeProfile.objects.create(user=user, employee=self.pekerja)
        self.client.force_login(user)
        response = self.client.get(reverse("payslips:pdf", args=[self.slip.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertIn("slip_gaji_2026_01.pdf", response["Content-Disposition"])
        self.assertTrue(response.content.startswith(b"%PDF"))

    def test_pdf_pekerja_lain_ditolak(self):
        from ess.models import EmployeeProfile

        user = User.objects.create_user(username="siti", password="rahsia123")
        EmployeeProfile.objects.create(user=user, employee=self.pekerja)
        self.client.force_login(user)
        response = self.client.get(reverse("payslips:pdf", args=[self.slip_lain.pk]))
        self.assertEqual(response.status_code, 403)

    def test_hr_boleh_buka_pdf_sesiapa(self):
        self.client.force_login(self.hr)
        response = self.client.get(reverse("payslips:pdf", args=[self.slip_lain.pk]))
        self.assertEqual(response.status_code, 200)

    def test_senarai_saya_sembunyi_draf(self):
        from ess.models import EmployeeProfile

        buat_slip(self.pekerja, bulan=2, status="draft", net_pay=D("100"))
        buat_slip(self.pekerja, bulan=3, status="paid", net_pay=D("3000"))
        user = User.objects.create_user(username="siti", password="rahsia123")
        EmployeeProfile.objects.create(user=user, employee=self.pekerja)
        self.client.force_login(user)
        response = self.client.get(reverse("payslips:my_list"))
        bulan = [p.month.month for p in response.context["rows"]]
        self.assertIn(1, bulan)
        self.assertNotIn(2, bulan)
        self.assertIn(3, bulan)

    def test_tiada_pautan_pekerja_jadi_senarai_kosong(self):
        user = User.objects.create_user(username="tiada", password="rahsia123")
        self.client.force_login(user)
        response = self.client.get(reverse("payslips:my_list"))
        self.assertFalse(response.context["linked"])
        self.assertEqual(list(response.context["rows"]), [])


@override_settings(EMAIL_BACKEND=IMEL_UJIAN, DEFAULT_FROM_EMAIL="hrms@contoh.my")
class HantarDariPaparanTests(TestCase):
    def setUp(self):
        self.hr = User.objects.create_superuser(username="hr", email="hr@contoh.my", password="rahsia123")
        self.client.force_login(self.hr)
        self.pekerja = buat_pekerja()
        EmployeeStatutory.objects.create(employee=self.pekerja, ic_no="900101105678")
        self.slip = buat_slip(self.pekerja)

    def test_hantar_satu_slip_lalu_paparan(self):
        response = self.client.post(reverse("payslips:send_one", args=[self.slip.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertIn("month=2026-01", response["Location"])
        self.assertEqual(PayslipEmailLog.objects.filter(payroll=self.slip, success=True).count(), 1)

    def test_hantar_semua_slip_bulan_dipilih(self):
        pekerja2 = buat_pekerja(emp_no="SLIP-2", email="ali@contoh.my")
        EmployeeStatutory.objects.create(employee=pekerja2, ic_no="880202105555")
        buat_slip(pekerja2)
        buat_slip(self.pekerja, bulan=2)
        response = self.client.post(reverse("payslips:send_all") + "?month=2026-01")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(PayslipEmailLog.objects.count(), 2)
        self.assertEqual(PayslipEmailLog.objects.filter(success=True).count(), 2)
        self.assertEqual(len(mail.outbox), 2)
