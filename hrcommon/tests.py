"""Ujian unit untuk hrcommon.utils."""

from datetime import date
from decimal import Decimal

from django.contrib.auth.models import AnonymousUser, Group, User
from django.test import TestCase

from core.models import Department, Employee
from ess.models import EmployeeProfile
from governance.models import DepartmentManager
from hrcommon import utils
from types import SimpleNamespace


def buat_pekerja(emp_no="HR-1", nama="Siti", email=None, **ubah):
    data = dict(emp_no=emp_no, first_name=nama, last_name="Aminah",
                email=email if email is not None else f"{emp_no.lower()}@contoh.my",
                job_title="Kerani", hire_date=date(2021, 1, 1),
                basic_salary=Decimal("3000"))
    data.update(ubah)
    return Employee.objects.create(**data)


class DecTests(TestCase):
    def test_obj_dengan_nilai_decimal(self):
        obj = type("O", (), {"amount": Decimal("123.45")})()
        self.assertEqual(utils.dec(obj, "amount"), Decimal("123.45"))

    def test_obj_dengan_nilai_none_guna_default(self):
        obj = type("O", (), {"amount": None})()
        self.assertEqual(utils.dec(obj, "amount"), Decimal("0"))

    def test_obj_tanpa_atribut_guna_default(self):
        obj = SimpleNamespace()
        self.assertEqual(utils.dec(obj, "amount"), Decimal("0"))
        self.assertEqual(utils.dec(obj, "amount", "5"), Decimal("5"))

    def test_nilai_string_tidak_valid_guna_default(self):
        obj = type("O", (), {"amount": "bukan-nombor"})()
        self.assertEqual(utils.dec(obj, "amount"), Decimal("0"))

    def test_atribut_callable_dipanggil(self):
        # Fungsi dalam kelas menjadi kaedah terikat; ia terima self.
        obj = type("O", (), {"amount": lambda self: "42"})()
        self.assertEqual(utils.dec(obj, "amount"), Decimal("42"))

    def test_default_string_tidak_valid(self):
        obj = SimpleNamespace()
        self.assertEqual(utils.dec(obj, "amount", "abc"), Decimal("0"))

    def test_nilai_negatif_dikekalkan(self):
        obj = type("O", (), {"amount": "-7.50"})()
        self.assertEqual(utils.dec(obj, "amount"), Decimal("-7.50"))


class IsHrTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="biasa", password="x")
        self.superuser = User.objects.create_superuser(
            username="super", email="s@contoh.my", password="x")
        self.hr_user = User.objects.create_user(username="hruser", password="x")
        g, _ = Group.objects.get_or_create(name="HR Admin")
        self.hr_user.groups.add(g)

    def test_superuser_adalah_hr(self):
        self.assertTrue(utils.is_hr(self.superuser))

    def test_pengguna_hr_admin_adalah_hr(self):
        self.assertTrue(utils.is_hr(self.hr_user))

    def test_pengguna_biasa_bukan_hr(self):
        self.assertFalse(utils.is_hr(self.user))

    def test_anonymous_bukan_hr(self):
        self.assertFalse(utils.is_hr(AnonymousUser()))

    def test_manager_sahaja_bukan_hr(self):
        manager = User.objects.create_user(username="mgr", password="x")
        g, _ = Group.objects.get_or_create(name="Manager")
        manager.groups.add(g)
        self.assertFalse(utils.is_hr(manager))


class EmployeeForUserTests(TestCase):
    def setUp(self):
        self.pekerja = buat_pekerja()
        self.user = User.objects.create_user(username="pekerja", password="x")
        self.lain = User.objects.create_user(username="lain", password="x")

    def test_tiada_profil_pulang_none(self):
        self.assertIsNone(utils.employee_for_user(self.user))

    def test_ada_profil_pulang_pekerja(self):
        EmployeeProfile.objects.create(user=self.user, employee=self.pekerja)
        self.assertEqual(utils.employee_for_user(self.user), self.pekerja)

    def test_profil_pengguna_lain_tidak_match(self):
        EmployeeProfile.objects.create(user=self.lain, employee=self.pekerja)
        self.assertIsNone(utils.employee_for_user(self.user))


class UserForEmployeeTests(TestCase):
    def setUp(self):
        self.pekerja = buat_pekerja()
        self.user = User.objects.create_user(username="pekerja", password="x")

    def test_tiada_profil_pulang_none(self):
        self.assertIsNone(utils.user_for_employee(self.pekerja))

    def test_ada_profil_pulang_user(self):
        EmployeeProfile.objects.create(user=self.user, employee=self.pekerja)
        self.assertEqual(utils.user_for_employee(self.pekerja), self.user)


class EmployeeEmailTests(TestCase):
    def setUp(self):
        self.pekerja = buat_pekerja(email="pekerja@contoh.my")
        self.user = User.objects.create_user(
            username="pekerja", password="x", email="user@contoh.my")

    def test_guna_email_pekerja_jika_ada(self):
        self.assertEqual(utils.employee_email(self.pekerja), "pekerja@contoh.my")

    def test_fallback_ke_email_user_jika_pekerja_tiada_email(self):
        pekerja = buat_pekerja(emp_no="HR-2", email="")
        EmployeeProfile.objects.create(user=self.user, employee=pekerja)
        self.assertEqual(utils.employee_email(pekerja), "user@contoh.my")

    def test_tiada_email_pulang_string_kosong(self):
        pekerja = buat_pekerja(emp_no="HR-3", email="")
        self.assertEqual(utils.employee_email(pekerja), "")

    def test_email_pekerja_diutamakan_atas_email_user(self):
        EmployeeProfile.objects.create(user=self.user, employee=self.pekerja)
        self.assertEqual(utils.employee_email(self.pekerja), "pekerja@contoh.my")


class HrUsersTests(TestCase):
    def setUp(self):
        g, _ = Group.objects.get_or_create(name="HR Admin")
        self.superuser = User.objects.create_superuser(
            username="super", email="s@contoh.my", password="x")
        self.hr_user = User.objects.create_user(username="hr", password="x")
        self.hr_user.groups.add(g)
        self.pengguna_biasa = User.objects.create_user(username="biasa", password="x")
        self.pengguna_pasif = User.objects.create_user(
            username="pasif", password="x", is_active=False)
        self.pengguna_pasif.groups.add(g)

    def test_senarai_hr_aktif_sahaja(self):
        senarai = list(utils.hr_users())
        self.assertIn(self.superuser, senarai)
        self.assertIn(self.hr_user, senarai)
        self.assertNotIn(self.pengguna_biasa, senarai)
        self.assertNotIn(self.pengguna_pasif, senarai)


class ManagerUsersTests(TestCase):
    def setUp(self):
        self.jabatan = Department.objects.create(name="Operasi")
        self.pekerja = buat_pekerja()
        self.pekerja.department = self.jabatan
        self.pekerja.save()
        self.manager = User.objects.create_user(username="manager", password="x")
        self.pasif = User.objects.create_user(username="pasif", password="x", is_active=False)

    def test_tiada_lantikan_pulang_senarai_kosong(self):
        self.assertEqual(utils.manager_users(self.pekerja), [])

    def test_pekerja_tiada_jabatan_pulang_senarai_kosong(self):
        pekerja = buat_pekerja(emp_no="HR-4")
        self.assertEqual(utils.manager_users(pekerja), [])

    def test_lantikan_aktif_dikembalikan(self):
        DepartmentManager.objects.create(
            department=self.jabatan, manager=self.manager)
        self.assertEqual(utils.manager_users(self.pekerja), [self.manager])

    def test_lantikan_pasif_dilangkau(self):
        DepartmentManager.objects.create(
            department=self.jabatan, manager=self.pasif)
        self.assertEqual(utils.manager_users(self.pekerja), [])

    def test_manager_lantikan_berbeza_jabatan_dilangkau(self):
        jabatan_lain = Department.objects.create(name="Kewangan")
        DepartmentManager.objects.create(department=jabatan_lain, manager=self.manager)
        self.assertEqual(utils.manager_users(self.pekerja), [])


class DigitsTests(TestCase):
    def test_digit_sahaja(self):
        self.assertEqual(utils.digits("012-345 678"), "012345678")

    def test_none_pulang_kosong(self):
        self.assertEqual(utils.digits(None), "")

    def test_nombor_integer(self):
        self.assertEqual(utils.digits(12345), "12345")

    def test_string_kosong(self):
        self.assertEqual(utils.digits(""), "")
