"""Ujian izin panel ``/admin/`` untuk staf bukan superuser.

Semua model yang didaftarkan dengan ``unfold.admin.ModelAdmin`` mesti
pulang 200 atau 403 sahaja, mengikut izin model pengguna. Kod 500
bermaksud templat atau tetapan admin rosak, jadi ujian ini mengesan
regresi awal.
"""

from datetime import date
from decimal import Decimal

from django.contrib import admin
from django.contrib.auth.models import Group, Permission, User
from django.db.models import Q
from django.test import TestCase
from django.urls import reverse
from unfold.admin import ModelAdmin

# 18 model yang ditukar daripada ``admin.site.register`` biasa.
MODELS = [
    ("core", "department"),
    ("core", "employee"),
    ("core", "leaverequest"),
    ("core", "attendance"),
    ("core", "claimtype"),
    ("core", "claim"),
    ("rbac", "role"),
    ("rbac", "rolepermission"),
    ("rbac", "userrole"),
    ("statutory", "companystatutory"),
    ("leaveplus", "leavepolicy"),
    ("leaveplus", "carryforward"),
    ("appraisals", "appraisalcriterion"),
    ("appraisals", "appraisalcycle"),
    ("appraisals", "appraisalscore"),
    ("offboarding", "offboardingtasktemplate"),
    ("auth", "user"),
    ("auth", "group"),
]


def _model(app_label, model_name):
    return next(
        model
        for model in admin.site._registry
        if model._meta.app_label == app_label
        and model._meta.model_name == model_name
    )


def _changelist_url(app_label, model_name):
    return reverse(f"admin:{app_label}_{model_name}_changelist")


def _izin(actions):
    """Izin untuk semua 18 model bagi tindakan yang diberi."""
    query = Q()
    for app_label, model_name in MODELS:
        for action in actions:
            query |= Q(
                content_type__app_label=app_label,
                codename=f"{action}_{model_name}",
            )
    return Permission.objects.filter(query)


def _staf(username, perms):
    """Cipta staf bukan superuser dengan izin yang diberi."""
    user = User.objects.create_user(
        username=username, password="kata-laluan-ujian", is_staff=True
    )
    user.user_permissions.set(perms)
    return User.objects.get(pk=user.pk)


def _url_tambah(app_label, model_name):
    return reverse(f"admin:{app_label}_{model_name}_add")


def _url_ubah(app_label, model_name, pk):
    return reverse(f"admin:{app_label}_{model_name}_change", args=[pk])


class AdminStaffPermissionTests(TestCase):
    def test_semua_model_guna_modeladmin_unfold(self):
        for app_label, model_name in MODELS:
            with self.subTest(model=f"{app_label}.{model_name}"):
                registered = admin.site._registry[_model(app_label, model_name)]
                cls = registered if isinstance(registered, type) else type(registered)
                self.assertTrue(issubclass(cls, ModelAdmin))

    def test_tanpa_izin_semua_model_pulang_403(self):
        # Staf tanpa izin model tidak boleh buka apa-apa senarai.
        self.client.force_login(_staf("staf-tanpa-izin", []))
        for app_label, model_name in MODELS:
            url = _changelist_url(app_label, model_name)
            with self.subTest(model=f"{app_label}.{model_name}"):
                self.assertEqual(self.client.get(url).status_code, 403, url)

    def test_dengan_izin_lihat_semua_model_pulang_200(self):
        staff = _staf("staf-izin-lihat", _izin(["view"]))
        self.client.force_login(staff)
        for app_label, model_name in MODELS:
            url = _changelist_url(app_label, model_name)
            with self.subTest(model=f"{app_label}.{model_name}"):
                self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_izin_satu_model_tidak_membuka_model_lain(self):
        staff = _staf(
            "staf-satu-izin",
            Permission.objects.filter(
                content_type__app_label="core", codename="view_employee"
            ),
        )
        self.client.force_login(staff)
        self.assertEqual(
            self.client.get(_changelist_url("core", "employee")).status_code, 200
        )
        for app_label, model_name in MODELS:
            if (app_label, model_name) == ("core", "employee"):
                continue
            url = _changelist_url(app_label, model_name)
            with self.subTest(model=f"{app_label}.{model_name}"):
                self.assertEqual(self.client.get(url).status_code, 403, url)

    def test_tiada_kod_500_pada_semua_model(self):
        # Gabungan izin bercampur: kod mesti 200 atau 403 sahaja.
        mixed = Permission.objects.filter(
            codename__in=[
                "view_employee",
                "change_employee",
                "view_user",
                "add_user",
                "change_user",
                "view_role",
            ]
        )
        self.client.force_login(_staf("staf-campur", mixed))
        for app_label, model_name in MODELS:
            url = _changelist_url(app_label, model_name)
            with self.subTest(model=f"{app_label}.{model_name}"):
                status = self.client.get(url).status_code
                self.assertIn(status, (200, 403), f"{url} pulang {status}")

    def test_halaman_tambah_dan_ubah(self):
        perms = Permission.objects.filter(
            content_type__app_label="auth",
            codename__in=["view_user", "add_user", "change_user"],
        )
        staff = _staf("staf-urus-pengguna", perms)
        self.client.force_login(staff)

        self.assertEqual(self.client.get(reverse("admin:auth_user_add")).status_code, 200)
        self.assertEqual(
            self.client.get(
                reverse("admin:auth_user_change", args=[staff.pk])
            ).status_code,
            200,
        )

        # Tiada izin tambah Pekerja: mesti 403, bukan 500.
        self.assertEqual(
            self.client.get(reverse("admin:core_employee_add")).status_code, 403
        )

    def test_tambah_pengguna_tanpa_izin_ubah_pulang_403(self):
        # UserAdmin Django melarang tambah pengguna tanpa izin ubah.
        perms = Permission.objects.filter(
            content_type__app_label="auth", codename__in=["view_user", "add_user"]
        )
        self.client.force_login(_staf("staf-tambah-sahaja", perms))
        self.assertEqual(self.client.get(reverse("admin:auth_user_add")).status_code, 403)

    def test_halaman_utama_admin_staf(self):
        self.client.force_login(_staf("staf-utama", []))
        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 200)


class AdminStaffFormPageTests(TestCase):
    """Halaman tambah dan ubah untuk semua 18 model."""

    @classmethod
    def setUpTestData(cls):
        from appraisals.models import Appraisal, AppraisalCriterion, AppraisalCycle, AppraisalScore
        from core.models import Attendance, Claim, ClaimType, Department, Employee, LeaveRequest
        from leaveplus.models import CarryForward, LeavePolicy
        from offboarding.models import OffboardingTaskTemplate
        from rbac.models import Role, RolePermission, UserRole
        from statutory.models import CompanyStatutory

        cls.department = Department.objects.create(name="Jabatan Ujian")
        cls.employee = Employee.objects.create(
            emp_no="UJI001",
            first_name="Ujian",
            last_name="Admin",
            email="ujian.admin@example.com",
            department=cls.department,
            job_title="Kerani",
            hire_date=date(2024, 1, 1),
        )
        cls.claim_type = ClaimType.objects.create(name="Claim Ujian")
        cls.user = User.objects.create_user(username="pengguna-ujian", password="p")
        cls.kumpulan = Group.objects.create(name="Kumpulan Ujian")
        cls.peranan = Role.objects.create(name="Peranan Ujian")

        # Satu rekod setiap model supaya halaman ubah boleh dibuka.
        cls.objek = {
            ("core", "department"): cls.department,
            ("core", "employee"): cls.employee,
            ("core", "claimtype"): cls.claim_type,
            ("core", "leaverequest"): LeaveRequest.objects.create(
                employee=cls.employee,
                leave_type="annual",
                start_date=date(2026, 1, 5),
                end_date=date(2026, 1, 6),
                reason="Ujian admin",
            ),
            ("core", "attendance"): Attendance.objects.create(
                employee=cls.employee, date=date(2026, 1, 5)
            ),
            ("core", "claim"): Claim.objects.create(
                employee=cls.employee,
                claim_type=cls.claim_type,
                claim_date=date(2026, 1, 5),
                amount=Decimal("10.00"),
                description="Ujian admin",
            ),
            ("rbac", "role"): cls.peranan,
            ("rbac", "rolepermission"): RolePermission.objects.create(
                role=cls.peranan, module="core", access="view"
            ),
            ("rbac", "userrole"): UserRole.objects.create(
                user=cls.user, role=cls.peranan
            ),
            ("statutory", "companystatutory"): CompanyStatutory.objects.create(),
            ("leaveplus", "leavepolicy"): LeavePolicy.objects.create(
                code="ujian-cuti", name="Polisi Ujian"
            ),
            ("leaveplus", "carryforward"): CarryForward.objects.create(
                employee=cls.employee,
                from_year=2025,
                days=Decimal("1.0"),
                expires_on=date(2026, 12, 31),
            ),
            ("appraisals", "appraisalcriterion"): AppraisalCriterion.objects.create(
                name="Kriteria Ujian"
            ),
            ("appraisals", "appraisalcycle"): AppraisalCycle.objects.create(
                name="Kitaran Ujian",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 12, 31),
            ),
            ("auth", "user"): cls.user,
            ("auth", "group"): cls.kumpulan,
        }
        kitaran = cls.objek[("appraisals", "appraisalcycle")]
        cls.objek[("appraisals", "appraisal")] = Appraisal.objects.create(
            employee=cls.employee, cycle=kitaran
        )
        cls.objek[("appraisals", "appraisalscore")] = AppraisalScore.objects.create(
            appraisal=cls.objek[("appraisals", "appraisal")],
            criterion_name="Kriteria Ujian",
        )
        cls.objek[("offboarding", "offboardingtasktemplate")] = (
            OffboardingTaskTemplate.objects.create(title="Tugas Ujian")
        )

    def test_halaman_tambah_tanpa_izin_pulang_403(self):
        self.client.force_login(_staf("borang-tanpa-izin", []))
        for app_label, model_name in MODELS:
            url = _url_tambah(app_label, model_name)
            with self.subTest(model=f"{app_label}.{model_name}"):
                self.assertEqual(self.client.get(url).status_code, 403, url)

    def test_halaman_tambah_dengan_izin_pulang_200(self):
        perms = _izin(["view", "add", "change"])
        self.client.force_login(_staf("borang-izin-tambah", perms))
        for app_label, model_name in MODELS:
            url = _url_tambah(app_label, model_name)
            with self.subTest(model=f"{app_label}.{model_name}"):
                self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_halaman_ubah_tanpa_izin_pulang_403(self):
        self.client.force_login(_staf("bos-tanpa-izin", []))
        for app_label, model_name in MODELS:
            url = _url_ubah(app_label, model_name, self.objek[(app_label, model_name)].pk)
            with self.subTest(model=f"{app_label}.{model_name}"):
                self.assertEqual(self.client.get(url).status_code, 403, url)

    def test_halaman_ubah_dengan_izin_pulang_200(self):
        perms = _izin(["view", "change"])
        self.client.force_login(_staf("borang-izin-ubah", perms))
        for app_label, model_name in MODELS:
            url = _url_ubah(app_label, model_name, self.objek[(app_label, model_name)].pk)
            with self.subTest(model=f"{app_label}.{model_name}"):
                self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_tiada_500_pada_halaman_tambah_dan_ubah(self):
        # Izin separa: setiap halaman mesti 200 atau 403 sahaja.
        perms = Permission.objects.filter(
            codename__in=[
                "view_employee",
                "change_employee",
                "view_user",
                "add_user",
                "change_user",
                "view_role",
                "add_role",
                "change_role",
            ]
        )
        self.client.force_login(_staf("borang-campur", perms))
        for app_label, model_name in MODELS:
            pk = self.objek[(app_label, model_name)].pk
            for url in (
                _url_tambah(app_label, model_name),
                _url_ubah(app_label, model_name, pk),
            ):
                with self.subTest(url=url):
                    status = self.client.get(url).status_code
                    self.assertIn(status, (200, 403), f"{url} pulang {status}")
