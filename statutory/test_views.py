"""Ujian paparan muat turun dan kawalan akses modul statutory.

Meliputi fail KWSP, PERKESO, CP39 dan bank, penyekat maklumat tidak lengkap,
serta akses HR sahaja.
"""

from datetime import date
from decimal import Decimal as D

from django.contrib.auth.models import Group, User
from django.test import RequestFactory, TestCase
from django.urls import reverse

from core.models import Department, Employee, Payroll
from rbac.models import Role, RolePermission, UserRole
from . import views
from .models import CompanyStatutory, EmployeeStatutory


def buat_pekerja(emp_no="ST-1", **ubah):
    data = dict(
        emp_no=emp_no,
        first_name="Siti",
        last_name="Aminah",
        email=f"{emp_no.lower()}@contoh.my",
        job_title="Kerani",
        hire_date=date(2021, 1, 1),
        status="active",
        basic_salary=D("3000"),
        bank_name="Maybank",
        bank_account_no="1122334455",
    )
    data.update(ubah)
    return Employee.objects.create(**data)


def buat_pengguna(username, group=None, **ubah):
    user = User.objects.create_user(username=username, password="rahsia123", **ubah)
    if group:
        g, _ = Group.objects.get_or_create(name=group)
        user.groups.add(g)
    return user


class AsasStatutory(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.jabatan = Department.objects.create(name="Kewangan")
        cls.pekerja = buat_pekerja(department=cls.jabatan)
        cls.info_lengkap = dict(
            employee=cls.pekerja,
            ic_no="900101-01-5555",
            epf_member_no="123456",
            tax_ref_no="SG 531367-08",
            tax_wife_code="0",
            bank_name="Maybank",
            bank_account_no="1122334455",
        )
        cls.hr = buat_pengguna("hr-stat", "HR Admin")
        cls.manager = buat_pengguna("manager-stat", "Manager")
        cls.pekerja_biasa = buat_pengguna("pekerja-stat", "Employee")

    def setUp(self):
        self.company = CompanyStatutory.load()
        self.company.company_name = "Samara Sdn Bhd"
        self.company.perkeso_employer_code = "A1234567890B"
        self.company.mycoid_ssm = "202001000001"
        self.company.epf_employer_no = "12345678"
        self.company.lhdn_employer_no = "E 908915-10"
        self.company.lhdn_hq_no = ""
        self.company.save()
        self.stat = EmployeeStatutory.objects.create(**self.info_lengkap)
        self.payroll = Payroll.objects.create(
            employee=self.pekerja,
            month=date(2026, 1, 1),
            basic_salary=D("3000"),
            epf_employer=D("390"),
            epf_employee=D("330"),
            socso_employer=D("51.65"),
            socso_employee=D("14.75"),
            eis_employer=D("5.90"),
            eis_employee=D("5.90"),
            pcb=D("109.85"),
            net_pay=D("2649.35"),
            status="paid",
        )

    def url_download(self, kind, month="2026-01", extra=""):
        return reverse("statutory:download", args=[kind]) + f"?month={month}{extra}"


class MuatTurunKwspTests(AsasStatutory):
    def test_fail_kwsp_csv(self):
        self.client.force_login(self.hr)
        response = self.client.get(self.url_download("epf"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv")
        self.assertIn("kwsp_2026-01.csv", response["Content-Disposition"])
        self.assertEqual(
            response.content.decode().strip(),
            "123456,900101-01-5555,SITI AMINAH,3000.00,390,330",
        )

    def test_fail_kwsp_dengan_header(self):
        self.client.force_login(self.hr)
        response = self.client.get(self.url_download("epf", extra="&header=1"))
        baris = response.content.decode().splitlines()
        self.assertEqual(baris[0], "No Ahli KWSP,No KP,Nama,Upah,Syer Majikan,Syer Pekerja")
        self.assertEqual(len(baris), 2)

    def test_amaran_no_ahli_kwsp_tidak_menyekat_muat_turun(self):
        self.stat.epf_member_no = ""
        self.stat.save()
        self.client.force_login(self.hr)
        response = self.client.get(self.url_download("epf"))
        self.assertEqual(response.status_code, 200)
        self.assertIn(",900101-01-5555,SITI AMINAH", response.content.decode())

    def test_no_kp_salah_tidak_menyekat_muat_turun_kwsp(self):
        # No. KP salah hanya menyekat PERKESO dan CP39, bukan KWSP.
        self.stat.ic_no = "123"
        self.stat.save()
        self.client.force_login(self.hr)
        response = self.client.get(self.url_download("epf"))
        self.assertEqual(response.status_code, 200)


class MuatTurunPerkesoTests(AsasStatutory):
    def test_fail_perkeso_format_gabungan(self):
        self.client.force_login(self.hr)
        response = self.client.get(self.url_download("perkeso"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/plain")
        self.assertIn("perkeso_2026-01.txt", response["Content-Disposition"])
        baris = response.content.decode().split("\r\n")[0]
        self.assertEqual(len(baris), 278)
        self.assertEqual(baris[0:12], "A1234567890B")
        self.assertEqual(baris[32:44], "900101015555")
        self.assertEqual(baris[194:200], "012026")
        self.assertEqual(baris[200:214], "00000000300000")
        self.assertEqual(baris[214:220], "005165")
        self.assertEqual(baris[220:226], "001475")
        self.assertEqual(baris[226:232], "000590")
        self.assertEqual(baris[232:238], "000590")

    def test_pekerja_asing_guna_no_ssfw(self):
        self.pekerja.emp_no = "ST-2"
        self.pekerja.email = "asing@contoh.my"
        self.pekerja.save()
        self.payroll.employee = self.pekerja
        self.payroll.save()
        self.stat.employee = self.pekerja
        self.stat.ic_no = ""
        self.stat.passport_no = "E1234567"
        self.stat.is_foreign = True
        self.stat.country_code = "ID"
        self.stat.socso_foreign_no = "S1234567890"
        self.stat.save()
        self.client.force_login(self.hr)
        response = self.client.get(self.url_download("perkeso"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content.decode()[32:44].strip(), "S1234567890")

    def test_kod_majikan_perkeso_tiada_menyekat(self):
        self.company.perkeso_employer_code = ""
        self.company.save()
        self.client.force_login(self.hr)
        response = self.client.get(self.url_download("perkeso"))
        self.assertRedirects(response, "/statutory/?month=2026-01", fetch_redirect_response=False)


class MuatTurunCp39Tests(AsasStatutory):
    def test_fail_cp39_header_dan_detail(self):
        self.client.force_login(self.hr)
        response = self.client.get(self.url_download("cp39"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("009089151001_2026.txt", response["Content-Disposition"])
        baris = response.content.decode().splitlines()
        self.assertEqual(len(baris), 2)
        self.assertEqual(len(baris[0]), 57)
        self.assertEqual(baris[0][0], "H")
        self.assertEqual(baris[0][27:37], "0000010985")
        self.assertEqual(len(baris[1]), 136)
        self.assertEqual(baris[1][0], "D")
        self.assertEqual(baris[1][1:11], "0053136708")
        self.assertEqual(baris[1][110:118], "00010985")

    def test_pcb_sifar_tidak_dimasukkan(self):
        self.payroll.pcb = D("0")
        self.payroll.save()
        self.client.force_login(self.hr)
        response = self.client.get(self.url_download("cp39"))
        baris = response.content.decode().splitlines()
        self.assertEqual(len(baris), 1)
        self.assertEqual(baris[0][37:42], "00000")

    def test_no_kp_salah_menyekat_cp39(self):
        self.stat.ic_no = "123"
        self.stat.save()
        self.client.force_login(self.hr)
        response = self.client.get(self.url_download("cp39"), follow=True)
        self.assertContains(response, "No. KP mesti 12 digit")


class MuatTurunBankTests(AsasStatutory):
    def test_fail_bank_generik(self):
        self.client.force_login(self.hr)
        response = self.client.get(self.url_download("bank"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("bank_2026-01.csv", response["Content-Disposition"])
        baris = response.content.decode().splitlines()
        self.assertEqual(baris[0], "Bank,No Akaun,Nama Penerima,Jumlah (RM),Rujukan")
        self.assertEqual(baris[1], "Maybank,1122334455,SITI AMINAH,2649.35,GAJI 01/2026")

    def test_net_pay_sifar_tidak_dimasukkan(self):
        self.payroll.net_pay = D("0")
        self.payroll.save()
        self.client.force_login(self.hr)
        response = self.client.get(self.url_download("bank"))
        self.assertEqual(len(response.content.decode().splitlines()), 1)


class MuatTurunRalatTests(AsasStatutory):
    def test_tiada_payroll_pada_bulan_itu(self):
        self.client.force_login(self.hr)
        response = self.client.get(self.url_download("epf", month="2026-02"))
        self.assertRedirects(response, "/statutory/?month=2026-02", fetch_redirect_response=False)

    def test_jenis_tidak_dikenali_dihantar_ke_home(self):
        self.client.force_login(self.hr)
        response = self.client.get(self.url_download("xyz"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], reverse("statutory:home"))

    def test_pekerja_tanpa_rekod_statutori_menyekat(self):
        EmployeeStatutory.objects.all().delete()
        self.client.force_login(self.hr)
        response = self.client.get(self.url_download("epf"), follow=True)
        self.assertContains(response, "maklumat statutori belum diisi")

    def test_no_akaun_bank_tiada_menyekat_fail_bank(self):
        self.stat.bank_account_no = ""
        self.stat.save()
        self.client.force_login(self.hr)
        response = self.client.get(self.url_download("bank"))
        self.assertRedirects(response, "/statutory/?month=2026-01", fetch_redirect_response=False)


class KawalanAksesStatutoryTests(AsasStatutory):
    def test_hr_boleh_buka_home(self):
        self.client.force_login(self.hr)
        response = self.client.get(reverse("statutory:home"), {"month": "2026-01"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["month"], date(2026, 1, 1))
        self.assertTrue(response.context["summary"]["epf"]["ready"])

    def test_manager_dihalang_middleware(self):
        self.client.force_login(self.manager)
        for url in (reverse("statutory:home"), reverse("statutory:employee_list"),
                    self.url_download("epf")):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertRedirects(response, "/ess/", fetch_redirect_response=False)

    def test_pekerja_biasa_dihalang_middleware(self):
        self.client.force_login(self.pekerja_biasa)
        response = self.client.get(reverse("statutory:home"))
        self.assertRedirects(response, "/ess/", fetch_redirect_response=False)

    def test_tanpa_log_masuk_dihantar_ke_login(self):
        response = self.client.get(reverse("statutory:home"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response["Location"])

    def test_peranan_bukan_hr_ditolak_oleh_hr_only(self):
        # Peranan Auditor lulus middleware (lihat sahaja) tetapi bukan HR Admin.
        role = Role.objects.create(name="Auditor Ujian", base_level="hr")
        RolePermission.objects.create(role=role, module="statutory", access="view")
        auditor = buat_pengguna("auditor-stat")
        UserRole.objects.create(user=auditor, role=role)
        self.client.force_login(auditor)
        response = self.client.get(reverse("statutory:home"))
        self.assertEqual(response.status_code, 403)


class HalamanStatutoryTests(AsasStatutory):
    def test_home_tunjuk_semua_siap(self):
        self.client.force_login(self.hr)
        response = self.client.get(reverse("statutory:home"), {"month": "2026-01"})
        for kind in ("epf", "perkeso", "cp39", "bank"):
            self.assertTrue(response.context["summary"][kind]["ready"], kind)
        self.assertEqual(response.context["missing_rows"], [])
        self.assertTrue(response.context["company_ok"])

    def test_bulan_tidak_sah_guna_bulan_semasa(self):
        self.client.force_login(self.hr)
        response = self.client.get(reverse("statutory:home"), {"month": "salah"})
        hari_ini = date.today().replace(day=1)
        self.assertEqual(response.context["month"], hari_ini)

    def test_simpan_maklumat_syarikat(self):
        self.client.force_login(self.hr)
        response = self.client.post(reverse("statutory:company_edit"), {
            "company_name": "Syarikat Baru",
            "perkeso_employer_code": "B999",
            "mycoid_ssm": "123",
            "epf_employer_no": "88888",
            "lhdn_employer_no": "E 123",
            "lhdn_hq_no": "",
        })
        self.assertRedirects(response, reverse("statutory:home"), fetch_redirect_response=False)
        self.company.refresh_from_db()
        self.assertEqual(self.company.company_name, "Syarikat Baru")

    def test_senarai_pekerja_statutori(self):
        self.client.force_login(self.hr)
        response = self.client.get(reverse("statutory:employee_list"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total"], 1)
        self.assertEqual(response.context["incomplete"], 0)

    def test_fill_defaults_cipta_untuk_pekerja_aktif_sahaja(self):
        baru = buat_pekerja(emp_no="ST-2", first_name="Ali", last_name="Bakar", is_foreign_worker=True)
        buat_pekerja(emp_no="ST-3", first_name="Sudah", last_name="Berhenti", status="resigned")
        self.client.force_login(self.hr)
        response = self.client.post(reverse("statutory:fill_defaults"))
        self.assertRedirects(response, reverse("statutory:employee_list"), fetch_redirect_response=False)
        rekod = EmployeeStatutory.objects.get(employee=baru)
        self.assertTrue(rekod.is_foreign)
        self.assertEqual(rekod.bank_account_no, "1122334455")
        self.assertFalse(EmployeeStatutory.objects.filter(employee__emp_no="ST-3").exists())
        # Rekod sedia ada tidak ditimpa.
        self.stat.refresh_from_db()
        self.assertEqual(self.stat.ic_no, "900101-01-5555")

    def test_fill_defaults_get_tidak_cipta(self):
        baru = buat_pekerja(emp_no="ST-2", first_name="Ali", last_name="Bakar")
        self.client.force_login(self.hr)
        response = self.client.get(reverse("statutory:fill_defaults"))
        self.assertRedirects(response, reverse("statutory:employee_list"), fetch_redirect_response=False)
        self.assertFalse(EmployeeStatutory.objects.filter(employee=baru).exists())

    def test_edit_rekod_statutori_pekerja(self):
        self.client.force_login(self.hr)
        response = self.client.post(reverse("statutory:employee_edit", args=[self.pekerja.pk]), {
            "ic_no": "900101015555",
            "passport_no": "",
            "country_code": "",
            "is_foreign": "",
            "socso_foreign_no": "",
            "epf_member_no": "654321",
            "tax_ref_no": "SG 531367-08",
            "tax_wife_code": "0",
            "bank_name": "CIMB",
            "bank_account_no": "9988776655",
        })
        self.assertRedirects(response, reverse("statutory:employee_list"), fetch_redirect_response=False)
        self.stat.refresh_from_db()
        self.assertEqual(self.stat.epf_member_no, "654321")
        self.assertEqual(self.stat.bank_name, "CIMB")


class FungsiPembantuTests(AsasStatutory):
    def test_wages_of_guna_gross_pay(self):
        self.assertEqual(views.wages_of(self.payroll), D("3000"))

    def test_wages_of_fallback_jumlah_komponen(self):
        from types import SimpleNamespace
        p = SimpleNamespace(basic_salary=D("1000"), allowance=D("200"), overtime=D("50"), bonus=D("100"))
        self.assertEqual(views.wages_of(p), D("1350"))

    def test_parse_month_sah_dan_tidak_sah(self):
        factory = RequestFactory()
        self.assertEqual(views.parse_month(factory.get("/?month=2026-07")), date(2026, 7, 1))
        self.assertEqual(
            views.parse_month(factory.get("/?month=abc")),
            date.today().replace(day=1),
        )

    def test_is_blocking_beza_amaran(self):
        self.assertTrue(views.is_blocking("Siti: No. KP mesti 12 digit."))
        self.assertFalse(views.is_blocking("Siti: No. ahli KWSP kosong (amaran)."))

    def test_collect_issues_syarikat_dan_pekerja(self):
        self.company.perkeso_employer_code = ""
        self.company.lhdn_employer_no = ""
        self.company.save()
        self.stat.epf_member_no = ""
        self.stat.save()
        from .views import collect_issues, payrolls_for
        issues, company_errors = collect_issues(payrolls_for(date(2026, 1, 1)), self.company)
        self.assertIn("Kod majikan PERKESO tiada.", company_errors["perkeso"])
        self.assertIn("No. majikan LHDN tiada.", company_errors["cp39"])
        self.assertTrue(any("(amaran)." in m for m in issues["epf"][self.payroll.pk]))
        self.assertEqual(company_errors["epf"], [])
