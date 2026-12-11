"""Ujian izin panel ``/admin/`` untuk staf bukan superuser.

Semua model yang didaftarkan dengan ``unfold.admin.ModelAdmin`` mesti
pulang 200 atau 403 sahaja, mengikut izin model pengguna. Kod 500
bermaksud templat atau tetapan admin rosak, jadi ujian ini mengesan
regresi awal.
"""

from django.contrib import admin
from django.contrib.auth.models import Permission, User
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


def _view_permissions():
    lookups = [
        Permission.objects.get(
            content_type__app_label=app_label,
            codename=f"view_{model_name}",
        )
        for app_label, model_name in MODELS
    ]
    return lookups


class AdminStaffPermissionTests(TestCase):
    def _staff(self, username, perms):
        user = User.objects.create_user(
            username=username, password="kata-laluan-ujian", is_staff=True
        )
        user.user_permissions.set(perms)
        return User.objects.get(pk=user.pk)

    def test_semua_model_guna_modeladmin_unfold(self):
        for app_label, model_name in MODELS:
            with self.subTest(model=f"{app_label}.{model_name}"):
                registered = admin.site._registry[_model(app_label, model_name)]
                cls = registered if isinstance(registered, type) else type(registered)
                self.assertTrue(issubclass(cls, ModelAdmin))

    def test_tanpa_izin_semua_model_pulang_403(self):
        # Staf tanpa izin model tidak boleh buka apa-apa senarai.
        self.client.force_login(self._staff("staf-tanpa-izin", []))
        for app_label, model_name in MODELS:
            url = _changelist_url(app_label, model_name)
            with self.subTest(model=f"{app_label}.{model_name}"):
                self.assertEqual(self.client.get(url).status_code, 403, url)

    def test_dengan_izin_lihat_semua_model_pulang_200(self):
        staff = self._staff("staf-izin-lihat", _view_permissions())
        self.client.force_login(staff)
        for app_label, model_name in MODELS:
            url = _changelist_url(app_label, model_name)
            with self.subTest(model=f"{app_label}.{model_name}"):
                self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_izin_satu_model_tidak_membuka_model_lain(self):
        staff = self._staff(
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
        self.client.force_login(self._staff("staf-campur", mixed))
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
        staff = self._staff("staf-urus-pengguna", perms)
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
        self.client.force_login(self._staff("staf-tambah-sahaja", perms))
        self.assertEqual(self.client.get(reverse("admin:auth_user_add")).status_code, 403)

    def test_halaman_utama_admin_staf(self):
        self.client.force_login(self._staff("staf-utama", []))
        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 200)
