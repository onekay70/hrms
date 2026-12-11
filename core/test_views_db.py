"""Ujian integrasi yang sentuh pangkalan data sebenar.

Fail ujian lain guna ``unittest.TestCase`` dan tidak sentuh pangkalan data.
``django.test.TestCase`` di sini paksa Django cipta pangkalan data ujian
(``test_hrms`` pada PostgreSQL) dan jalankan semua migrasi. Ujian ini hanya
berjalan atas PostgreSQL supaya keputusan lulus bermaksud PostgreSQL teruji,
bukan SQLite.
"""

from datetime import date
from decimal import Decimal as D
from unittest import skipUnless

from django.contrib.auth.models import Group, User
from django.db import connection
from django.test import TestCase
from django.urls import reverse

from .models import Department, Employee, Payroll


@skipUnless(connection.vendor == "postgresql", "Ujian ini hanya untuk PostgreSQL")
class PayrollGenerateViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.department = Department.objects.create(name="Kewangan")
        cls.employee = Employee.objects.create(
            emp_no="EMP900",
            first_name="Ujian",
            last_name="Payroll",
            email="ujian.payroll@example.com",
            department=cls.department,
            job_title="Kerani",
            hire_date=date(2024, 1, 1),
            status="active",
            basic_salary=D("3000"),
            tax_category=1,
            children_count=0,
        )
        cls.resigned = Employee.objects.create(
            emp_no="EMP901",
            first_name="Sudah",
            last_name="Berhenti",
            email="sudah.berhenti@example.com",
            department=cls.department,
            job_title="Kerani",
            hire_date=date(2024, 1, 1),
            status="resigned",
            basic_salary=D("3000"),
            tax_category=1,
            children_count=0,
        )
        hr_group, _ = Group.objects.get_or_create(name="HR Admin")
        cls.hr_user = User.objects.create_user(username="hr-ujian")
        cls.hr_user.groups.add(hr_group)

    def test_generate_payroll_for_active_employee_only(self):
        self.client.force_login(self.hr_user)
        response = self.client.post(
            reverse("payroll_generate"), {"month": "2026-01"}
        )
        self.assertRedirects(
            response, "/payroll/?month=2026-01", fetch_redirect_response=False
        )

        payroll = Payroll.objects.get(employee=self.employee)
        self.assertEqual(payroll.month, date(2026, 1, 1))
        self.assertEqual(payroll.status, "draft")
        # Gaji RM3000, kategori 1, tiada anak: PCB automatik 0 (ujian tulen
        # dalam test_payroll.py sahkan kadar EPF/SOCSO/EIS yang sama).
        self.assertEqual(payroll.epf_employee, D("330.00"))
        self.assertEqual(payroll.socso_employee, D("14.75"))
        self.assertEqual(payroll.eis_employee, D("5.90"))
        self.assertEqual(payroll.pcb, D("0.00"))
        self.assertEqual(payroll.net_pay, D("2649.35"))
        self.assertFalse(Payroll.objects.filter(employee=self.resigned).exists())

    def test_generate_twice_does_not_duplicate(self):
        self.client.force_login(self.hr_user)
        for _ in range(2):
            self.client.post(reverse("payroll_generate"), {"month": "2026-01"})
        self.assertEqual(Payroll.objects.filter(month=date(2026, 1, 1)).count(), 1)

    def test_anonymous_is_redirected_to_login(self):
        response = self.client.post(
            reverse("payroll_generate"), {"month": "2026-01"}
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)
        self.assertEqual(Payroll.objects.count(), 0)


@skipUnless(connection.vendor == "postgresql", "Ujian ini hanya untuk PostgreSQL")
class PayrollRbacMiddlewareTests(TestCase):
    """Middleware RBAC mesti halang modul payroll sebelum view berjalan."""

    @classmethod
    def setUpTestData(cls):
        cls.employee = Employee.objects.create(
            emp_no="EMP910",
            first_name="RBAC",
            last_name="Ujian",
            email="rbac.ujian@example.com",
            job_title="Kerani",
            hire_date=date(2024, 1, 1),
            status="active",
            basic_salary=D("3000"),
            tax_category=1,
            children_count=0,
        )
        cls.manager_user = User.objects.create_user(username="manager-ujian")
        manager_group, _ = Group.objects.get_or_create(name="Manager")
        cls.manager_user.groups.add(manager_group)

        cls.plain_user = User.objects.create_user(username="pekerja-ujian")
        employee_group, _ = Group.objects.get_or_create(name="Employee")
        cls.plain_user.groups.add(employee_group)

    def test_manager_cannot_generate_payroll(self):
        self.client.force_login(self.manager_user)
        response = self.client.post(
            reverse("payroll_generate"), {"month": "2026-01"}
        )
        self.assertRedirects(response, "/ess/", fetch_redirect_response=False)
        self.assertEqual(Payroll.objects.count(), 0)

    def test_plain_employee_cannot_generate_payroll(self):
        self.client.force_login(self.plain_user)
        response = self.client.post(
            reverse("payroll_generate"), {"month": "2026-01"}
        )
        self.assertRedirects(response, "/ess/", fetch_redirect_response=False)
        self.assertEqual(Payroll.objects.count(), 0)
