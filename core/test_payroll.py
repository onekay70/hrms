from datetime import date
from decimal import Decimal as D
from types import SimpleNamespace
from unittest import TestCase

from .payroll import calculate_payroll, employer_total_cost, overtime_amount, unpaid_leave_amount, payroll_warnings
from .pcb import annual_tax, estimate_pcb, finalize


def emp(**kw):
    data = dict(basic_salary=D("3000"), tax_category=1, children_count=0)
    data.update(kw)
    return SimpleNamespace(**data)


class HelperTests(TestCase):
    def test_overtime_and_unpaid(self):
        self.assertEqual(unpaid_leave_amount(D("2600"), 2), D("200.00"))
        self.assertEqual(overtime_amount(D("2600"), 4), D("75.00"))
        self.assertEqual(overtime_amount(D("2600"), 4, "rest_day"), D("100.00"))
        self.assertEqual(overtime_amount(D("2600"), 4, "public_holiday"), D("150.00"))

    def test_basic_override_keeps_record(self):
        employee = emp(basic_salary=D("5000"))
        old = calculate_payroll(employee, basic=D("3000"))
        self.assertEqual(old["basic_salary"], D("3000"))
        self.assertEqual(calculate_payroll(employee)["basic_salary"], D("5000"))


class PcbTests(TestCase):
    def test_table_boundaries(self):
        self.assertEqual(annual_tax(5000), D("0"))
        self.assertEqual(annual_tax(35000), D("200"))
        self.assertEqual(annual_tax(35001), D("600.06"))
        self.assertEqual(annual_tax(20000, category=2), D("0"))

    def test_rounding_rule(self):
        self.assertEqual(finalize(D("287.02")), D("287.05"))
        self.assertEqual(finalize(D("152.06")), D("152.10"))
        self.assertEqual(finalize(D("123.4534")), D("123.45"))

    def test_non_resident(self):
        self.assertEqual(estimate_pcb(3000, 0, resident=False), D("900.00"))

    def test_low_income_has_no_pcb(self):
        self.assertEqual(estimate_pcb(D("3000"), D("330")), D("0.00"))

    def test_mid_income_january_hand_calculated(self):
        value = estimate_pcb(D("5000"), D("550"), socso_eis_employee=D("34.65"))
        self.assertEqual(value, D("109.85"))

    def test_bonus_increases_pcb(self):
        base = estimate_pcb(D("5000"), D("550"), socso_eis_employee=D("34.65"))
        with_bonus = estimate_pcb(D("5000"), D("550"), bonus=D("10000"), bonus_epf=D("1100"), socso_eis_employee=D("34.65"))
        self.assertGreater(with_bonus, base)


class PayrollTests(TestCase):
    def test_keys_unchanged(self):
        keys = {"basic_salary", "allowance", "overtime", "bonus", "claim_reimbursement", "unpaid_leave_deduction",
                "epf_employee", "epf_employer", "socso_employee", "socso_employer", "eis_employee", "eis_employer",
                "pcb", "other_deduction", "net_pay"}
        self.assertEqual(set(calculate_payroll(emp()).keys()), keys)

    def test_claim_added_to_net_only(self):
        base = calculate_payroll(emp())
        with_claim = calculate_payroll(emp(), claim_reimbursement=100)
        self.assertEqual(with_claim["net_pay"], base["net_pay"] + D("100"))
        self.assertEqual(with_claim["epf_employee"], base["epf_employee"])
        self.assertEqual(with_claim["claim_reimbursement"], D("100.00"))

    def test_rm3000_basic(self):
        r = calculate_payroll(emp())
        self.assertEqual((r["epf_employer"], r["epf_employee"]), (D("390.00"), D("330.00")))
        self.assertEqual((r["socso_employer"], r["socso_employee"]), (D("51.65"), D("14.75")))
        self.assertEqual((r["eis_employer"], r["eis_employee"]), (D("5.90"), D("5.90")))
        self.assertEqual(r["net_pay"], D("3000") - D("330") - D("14.75") - D("5.90"))

    def test_manual_pcb_still_works(self):
        r = calculate_payroll(emp(), pcb=50)
        self.assertEqual(r["pcb"], D("50.00"))

    def test_auto_pcb(self):
        r = calculate_payroll(emp(basic_salary=D("5000")), auto_pcb=True, month=1)
        self.assertGreater(r["pcb"], D("0"))

    def test_foreign_worker(self):
        r = calculate_payroll(emp(is_foreign_worker=True))
        self.assertEqual((r["epf_employer"], r["epf_employee"]), (D("60.00"), D("60.00")))
        self.assertEqual((r["eis_employer"], r["eis_employee"]), (D("0.00"), D("0.00")))

    def test_age_60_social_security(self):
        old = emp(date_of_birth=date(date.today().year - 65, 1, 1))
        r = calculate_payroll(old)
        self.assertEqual(r["socso_employee"], D("0.00"))
        self.assertEqual(r["eis_employer"], D("0.00"))

    def test_total_cost_and_warnings(self):
        r = calculate_payroll(emp())
        self.assertEqual(employer_total_cost(r), D("3000") + D("390") + D("51.65") + D("5.90"))
        self.assertTrue(any("Tarikh lahir" in w for w in payroll_warnings(emp())))
