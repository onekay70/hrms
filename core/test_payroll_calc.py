"""Ujian pengiraan payroll: potongan cuti tanpa gaji, elaun, PCB manual dan model Payroll."""

from datetime import date
from decimal import Decimal as D
from types import SimpleNamespace
from unittest import TestCase

from django.test import TestCase as DjangoTestCase

from .models import Employee, Payroll
from .payroll import calculate_payroll, employer_total_cost


def emp(**kw):
    data = dict(basic_salary=D("3000"), tax_category=1, children_count=0)
    data.update(kw)
    return SimpleNamespace(**data)


class PotonganCutiTanpaGajiTests(TestCase):
    def test_potongan_turunkan_upah_epf_socso_eis_dan_net(self):
        r = calculate_payroll(emp(basic_salary=D("2600")), unpaid_leave_deduction=D("200"))
        self.assertEqual(r["unpaid_leave_deduction"], D("200"))
        self.assertEqual(r["epf_employee"], D("264.00"))
        self.assertEqual(r["socso_employee"], D("11.75"))
        self.assertEqual(r["eis_employee"], D("4.70"))
        self.assertEqual(r["net_pay"], D("2119.55"))

    def test_potongan_lebih_besar_daripada_gaji_tiada_caruman(self):
        r = calculate_payroll(emp(basic_salary=D("2600")), unpaid_leave_deduction=D("5000"))
        self.assertEqual(r["epf_employee"], D("0.00"))
        self.assertEqual(r["epf_employer"], D("0.00"))
        self.assertEqual(r["socso_employee"], D("0.00"))
        self.assertEqual(r["eis_employee"], D("0.00"))


class ElaunDanOvertimeTests(TestCase):
    def test_elaun_naikkan_upah_dan_caruman(self):
        r = calculate_payroll(emp(), allowance=D("500"))
        self.assertEqual(r["epf_employee"], D("385.00"))
        self.assertEqual(r["socso_employee"], D("17.25"))
        self.assertEqual(r["eis_employee"], D("6.90"))
        self.assertEqual(r["net_pay"], D("3090.85"))

    def test_overtime_masuk_upah_untuk_caruman(self):
        r = calculate_payroll(emp(), overtime=D("100"))
        self.assertEqual(r["epf_employee"], D("341.00"))
        self.assertEqual(r["net_pay"], D("2737.65"))

    def test_kos_majikan_termasuk_elaun(self):
        r = calculate_payroll(emp(), allowance=D("500"))
        jangkaan = D("3500") + r["epf_employer"] + r["socso_employer"] + r["eis_employer"]
        self.assertEqual(employer_total_cost(r), jangkaan)


class PcbDanPotonganLainTests(TestCase):
    def test_pcb_manual_dan_potongan_lain_ditolak_dari_net(self):
        r = calculate_payroll(emp(), pcb=D("100"), other_deduction=D("50"))
        self.assertEqual(r["pcb"], D("100.00"))
        self.assertEqual(r["net_pay"], D("2499.35"))

    def test_pcb_manual_tidak_ubah_caruman(self):
        asas = calculate_payroll(emp())
        dengan_pcb = calculate_payroll(emp(), pcb=D("100"))
        for medan in ("epf_employee", "epf_employer", "socso_employee", "eis_employee"):
            self.assertEqual(dengan_pcb[medan], asas[medan])


class PekerjaSeniorTests(TestCase):
    def test_60_tahun_epf_kekal_socso_majikan_sahaja(self):
        senior = emp(date_of_birth=date(date.today().year - 61, 1, 1))
        r = calculate_payroll(senior)
        self.assertEqual(r["epf_employee"], D("330.00"))
        self.assertEqual(r["socso_employee"], D("0.00"))
        self.assertGreater(r["socso_employer"], D("0"))
        self.assertEqual(r["eis_employee"], D("0.00"))


class ModelPayrollTests(DjangoTestCase):
    def test_kasar_dan_jumlah_potongan_pekerja(self):
        pekerja = Employee.objects.create(
            emp_no="UJI-PAYROLL-1",
            first_name="Ali",
            last_name="Abu",
            email="ali@contoh.my",
            job_title="Kerani",
            hire_date=date(2020, 1, 1),
            basic_salary=D("3000"),
        )
        rekod = Payroll.objects.create(
            employee=pekerja,
            month=date(2026, 12, 1),
            basic_salary=D("3000"),
            allowance=D("200"),
            overtime=D("50"),
            bonus=D("300"),
            unpaid_leave_deduction=D("100"),
            epf_employee=D("330"),
            socso_employee=D("14.75"),
            eis_employee=D("5.90"),
            pcb=D("0"),
            other_deduction=D("20"),
            net_pay=D("0"),
        )
        self.assertEqual(rekod.gross_pay, D("3550"))
        self.assertEqual(rekod.total_employee_deductions, D("470.65"))
