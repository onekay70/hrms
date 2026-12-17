import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from django.urls import reverse_lazy
from django.utils.translation import gettext_lazy as _

BASE_DIR = Path(__file__).resolve().parent.parent
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"


def _load_env_file(path):
    """Baca fail .env jika ada. Nilai sebenar dalam persekitaran diutamakan."""
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)


_load_env_file(BASE_DIR / ".env")

# Nilai produksi diambil dari pemboleh ubah persekitaran. Nilai lalai hanya untuk pembangunan.
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
if DEBUG:
    SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "django-insecure-change-me-in-production")
else:
    SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
    if len(SECRET_KEY) < 50 or SECRET_KEY.startswith("django-insecure-"):
        raise ImproperlyConfigured(
            "DJANGO_SECRET_KEY mesti diisi dengan nilai rawak sekurang-kurangnya 50 aksara apabila DJANGO_DEBUG=0."
        )
# Lalai selamat: hanya localhost. Produksi mesti tetapkan domain sebenar
# dalam DJANGO_ALLOWED_HOSTS, contoh: hrms.domain-anda.com
_default_hosts = "127.0.0.1,localhost" if DEBUG else "localhost"
ALLOWED_HOSTS = [h.strip() for h in os.environ.get("DJANGO_ALLOWED_HOSTS", _default_hosts).split(",") if h.strip()]

# Origin yang dipercayai untuk semakan CSRF di belakang proksi HTTPS.
# Contoh: https://hrms.domain-anda.com
CSRF_TRUSTED_ORIGINS = [
    o.strip() for o in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",") if o.strip()
]

# Tetapkan 1 hanya bila pelayan berada di belakang proksi yang menulis
# X-Forwarded-For. Jika tidak, IP pelanggan dipakai supaya nilai palsu
# tidak boleh melangkau had cubaan log masuk.
TRUST_X_FORWARDED_FOR = os.environ.get("DJANGO_TRUST_X_FORWARDED_FOR", "0") == "1"

INSTALLED_APPS = [
    "unfold",  # tema panel admin; mesti sebelum django.contrib.admin
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "core",
    "hrcommon",
    "ess",
    "roles",
    "governance",
    "documents",
    "onboarding",
    "offboarding",
    "appraisals",
    "reports",
    "rbac",
    "leaveplus",
    "payslips",
    "statutory",
    "bulkimport",
    "notifications",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "governance.middleware.AuditContextMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "roles.middleware.RoleAccessMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "hrms.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "roles.context_processors.roles",
                "core.context_processors.tema",
            ],
        },
    },
]

WSGI_APPLICATION = "hrms.wsgi.application"

# Pangkalan data dari pemboleh ubah persekitaran. Tanpa DJANGO_DB_NAME, guna SQLite.
_db_name = os.environ.get("DJANGO_DB_NAME", "")
_db_schema = os.environ.get("DJANGO_DB_SCHEMA", "")
if _db_name:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": _db_name,
            "USER": os.environ.get("DJANGO_DB_USER", "hrms_app"),
            "PASSWORD": os.environ.get("DJANGO_DB_PASSWORD", ""),
            "HOST": os.environ.get("DJANGO_DB_HOST", "127.0.0.1"),
            "PORT": os.environ.get("DJANGO_DB_PORT", "5432"),
            "CONN_MAX_AGE": int(os.environ.get("DJANGO_DB_CONN_MAX_AGE", "60")),
            "OPTIONS": {
                "connect_timeout": 5,
                **({"options": f"-c search_path={_db_schema},public"} if _db_schema else {}),
            },
        }
    }
else:
    if not DEBUG:
        raise ImproperlyConfigured(
            "DJANGO_DB_NAME mesti diisi apabila DJANGO_DEBUG=0. SQLite hanya untuk pembangunan."
        )
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "ms"
TIME_ZONE = "Asia/Kuala_Lumpur"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Tema panel /admin/ sahaja. Frontend staf (Bootstrap + HTMX) tidak terjejas.
# THEME tidak ditetapkan: penukar cerah/gelap kekal aktif mengikut pilihan pengguna.
UNFOLD = {
    "SITE_TITLE": "HRMS Admin",
    "SITE_HEADER": "HRMS Admin",
    "SITE_SUBHEADER": "Sistem Pengurusan Sumber Manusia",
    "SITE_SYMBOL": "admin_panel_settings",
    "SIDEBAR": {
        "show_search": True,
        "navigation": [
            {
                "title": _("Pengurusan Staf"),
                "separator": True,
                "items": [
                    {"title": _("Pekerja"), "icon": "group", "link": reverse_lazy("admin:core_employee_changelist"), "permission": lambda request, perm="core.view_employee": request.user.has_perm(perm)},
                    {"title": _("Profil Pekerja"), "icon": "person", "link": reverse_lazy("admin:ess_employeeprofile_changelist"), "permission": lambda request, perm="ess.view_employeeprofile": request.user.has_perm(perm)},
                    {"title": _("Pengguna"), "icon": "manage_accounts", "link": reverse_lazy("admin:auth_user_changelist"), "permission": lambda request, perm="auth.view_user": request.user.has_perm(perm)},
                    {"title": _("Kehadiran"), "icon": "schedule", "link": reverse_lazy("admin:core_attendance_changelist"), "permission": lambda request, perm="core.view_attendance": request.user.has_perm(perm)},
                    {"title": _("Pemberitahuan"), "icon": "notifications", "link": reverse_lazy("admin:notifications_notification_changelist"), "permission": lambda request, perm="notifications.view_notification": request.user.has_perm(perm)},
                ],
            },
            {
                "title": _("Cuti & Tuntutan"),
                "separator": True,
                "items": [
                    {"title": _("Permohonan Cuti"), "icon": "event", "link": reverse_lazy("admin:core_leaverequest_changelist"), "permission": lambda request, perm="core.view_leaverequest": request.user.has_perm(perm)},
                    {"title": _("Cuti Khas"), "icon": "beach_access", "link": reverse_lazy("admin:leaveplus_leaverequestplus_changelist"), "permission": lambda request, perm="leaveplus.view_leaverequestplus": request.user.has_perm(perm)},
                    {"title": _("Polisi Cuti"), "icon": "policy", "link": reverse_lazy("admin:leaveplus_leavepolicy_changelist"), "permission": lambda request, perm="leaveplus.view_leavepolicy": request.user.has_perm(perm)},
                    {"title": _("Claim"), "icon": "receipt_long", "link": reverse_lazy("admin:core_claim_changelist"), "permission": lambda request, perm="core.view_claim": request.user.has_perm(perm)},
                    {"title": _("Jenis Claim"), "icon": "sell", "link": reverse_lazy("admin:core_claimtype_changelist"), "permission": lambda request, perm="core.view_claimtype": request.user.has_perm(perm)},
                ],
            },
            {
                "title": _("Payroll & Bonus"),
                "separator": True,
                "items": [
                    {"title": _("Payroll"), "icon": "payments", "link": reverse_lazy("admin:core_payroll_changelist"), "permission": lambda request, perm="core.view_payroll": request.user.has_perm(perm)},
                    {"title": _("Tetapan Payroll"), "icon": "tune", "link": reverse_lazy("admin:core_payrollsettings_changelist"), "permission": lambda request, perm="core.view_payrollsettings": request.user.has_perm(perm)},
                    {"title": _("Bonus / Insentif"), "icon": "emoji_events", "link": reverse_lazy("admin:core_bonus_changelist"), "permission": lambda request, perm="core.view_bonus": request.user.has_perm(perm)},
                    {"title": _("Slip Gaji (Log E-mel)"), "icon": "mail", "link": reverse_lazy("admin:payslips_payslipemaillog_changelist"), "permission": lambda request, perm="payslips.view_payslipemaillog": request.user.has_perm(perm)},
                ],
            },
            {
                "title": _("Jabatan"),
                "separator": True,
                "items": [
                    {"title": _("Jabatan"), "icon": "corporate_fare", "link": reverse_lazy("admin:core_department_changelist"), "permission": lambda request, perm="core.view_department": request.user.has_perm(perm)},
                    {"title": _("Pengurus Jabatan"), "icon": "supervisor_account", "link": reverse_lazy("admin:governance_departmentmanager_changelist"), "permission": lambda request, perm="governance.view_departmentmanager": request.user.has_perm(perm)},
                ],
            },
            {
                "title": _("Dokumen"),
                "separator": True,
                "items": [
                    {"title": _("Dokumen Pekerja"), "icon": "folder_open", "link": reverse_lazy("admin:documents_employeedocument_changelist"), "permission": lambda request, perm="documents.view_employeedocument": request.user.has_perm(perm)},
                    {"title": _("Kategori Dokumen"), "icon": "category", "link": reverse_lazy("admin:documents_documentcategory_changelist"), "permission": lambda request, perm="documents.view_documentcategory": request.user.has_perm(perm)},
                    {"title": _("Keperluan Dokumen"), "icon": "assignment_turned_in", "link": reverse_lazy("admin:documents_jobdocumentrequirement_changelist"), "permission": lambda request, perm="documents.view_jobdocumentrequirement": request.user.has_perm(perm)},
                ],
            },
            {
                "title": _("Onboarding & Offboarding"),
                "separator": True,
                "items": [
                    {"title": _("Kes Onboarding"), "icon": "person_add", "link": reverse_lazy("admin:onboarding_onboardingcase_changelist"), "permission": lambda request, perm="onboarding.view_onboardingcase": request.user.has_perm(perm)},
                    {"title": _("Templat Onboarding"), "icon": "library_books", "link": reverse_lazy("admin:onboarding_onboardingtemplate_changelist"), "permission": lambda request, perm="onboarding.view_onboardingtemplate": request.user.has_perm(perm)},
                    {"title": _("Kes Offboarding"), "icon": "person_remove", "link": reverse_lazy("admin:offboarding_offboardingcase_changelist"), "permission": lambda request, perm="offboarding.view_offboardingcase": request.user.has_perm(perm)},
                ],
            },
            {
                "title": _("Penilaian Prestasi"),
                "separator": True,
                "items": [
                    {"title": _("Penilaian"), "icon": "star_rate", "link": reverse_lazy("admin:appraisals_appraisal_changelist"), "permission": lambda request, perm="appraisals.view_appraisal": request.user.has_perm(perm)},
                    {"title": _("Kitaran Penilaian"), "icon": "autorenew", "link": reverse_lazy("admin:appraisals_appraisalcycle_changelist"), "permission": lambda request, perm="appraisals.view_appraisalcycle": request.user.has_perm(perm)},
                ],
            },
            {
                "title": _("Tetapan Sistem"),
                "separator": True,
                "items": [
                    {"title": _("Peranan"), "icon": "badge", "link": reverse_lazy("admin:rbac_role_changelist"), "permission": lambda request, perm="rbac.view_role": request.user.has_perm(perm)},
                    {"title": _("Statutori Syarikat"), "icon": "account_balance", "link": reverse_lazy("admin:statutory_companystatutory_changelist"), "permission": lambda request, perm="statutory.view_companystatutory": request.user.has_perm(perm)},
                    {"title": _("Statutori Pekerja"), "icon": "contact_page", "link": reverse_lazy("admin:statutory_employeestatutory_changelist"), "permission": lambda request, perm="statutory.view_employeestatutory": request.user.has_perm(perm)},
                    {"title": _("Import Pukal"), "icon": "upload_file", "link": reverse_lazy("admin:bulkimport_importjob_changelist"), "permission": lambda request, perm="bulkimport.view_importjob": request.user.has_perm(perm)},
                    {"title": _("Log Audit"), "icon": "history", "link": reverse_lazy("admin:governance_auditlog_changelist"), "permission": lambda request, perm="governance.view_auditlog": request.user.has_perm(perm)},
                ],
            },
        ],
    },
}

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "dashboard"
LOGOUT_REDIRECT_URL = "login"
TEST_RUNNER = "core.test_htmx_modal_browser._ThreadedDiscoverRunner"

# E-mel. Pembangunan cetak ke konsol; produksi guna SMTP dari pemboleh ubah persekitaran.
DEFAULT_FROM_EMAIL = os.environ.get("DJANGO_DEFAULT_FROM_EMAIL", "hrms@localhost")
EMAIL_BACKEND = os.environ.get(
    "DJANGO_EMAIL_BACKEND",
    "django.core.mail.backends.console.EmailBackend" if DEBUG else "django.core.mail.backends.smtp.EmailBackend",
)
EMAIL_HOST = os.environ.get("DJANGO_EMAIL_HOST", "localhost")
EMAIL_PORT = int(os.environ.get("DJANGO_EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.environ.get("DJANGO_EMAIL_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("DJANGO_EMAIL_PASSWORD", "")
EMAIL_USE_TLS = os.environ.get("DJANGO_EMAIL_USE_TLS", "1") == "1"
EMAIL_TIMEOUT = 10
# Hantar juga e-mel untuk notifikasi dalam sistem.
NOTIFICATIONS_EMAIL = os.environ.get("DJANGO_NOTIFICATIONS_EMAIL", "0") == "1"

# Produksi mesti guna SMTP yang lengkap, supaya e-mel set semula berfungsi.
# Jika tidak lengkap, aplikasi berhenti pada permulaan dengan mesej jelas.
if not DEBUG:
    _smtp_backend = "django.core.mail.backends.smtp.EmailBackend"
    if EMAIL_BACKEND == _smtp_backend:
        _hilang = []
        if not EMAIL_HOST:
            _hilang.append("DJANGO_EMAIL_HOST")
        if not EMAIL_HOST_USER:
            _hilang.append("DJANGO_EMAIL_USER")
        if not EMAIL_HOST_PASSWORD:
            _hilang.append("DJANGO_EMAIL_PASSWORD")
        if not DEFAULT_FROM_EMAIL or DEFAULT_FROM_EMAIL.endswith("@localhost"):
            _hilang.append("DJANGO_DEFAULT_FROM_EMAIL (alamat penghantar sebenar)")
        if _hilang:
            raise ImproperlyConfigured(
                "Tetapan SMTP produksi tidak lengkap: " + ", ".join(_hilang) + ". "
                "Isi nilai ini dalam .env pelayan, contoh lihat .env.example."
            )
    elif EMAIL_BACKEND.endswith("console.EmailBackend"):
        raise ImproperlyConfigured(
            "Produksi tidak boleh guna console email backend. "
            "Tetapkan DJANGO_EMAIL_BACKEND kepada SMTP atau inbox ujian."
        )

# Tetapan keselamatan produksi. Pembangunan (DEBUG=1) tidak terjejas.
if not DEBUG:
    # ALLOWED_HOSTS=* ditolak secara senyap dalam tetapan lalai supaya
    # hos yang salah tidak terlepas ke produksi.
    if "*" in ALLOWED_HOSTS:
        raise ImproperlyConfigured(
            "DJANGO_ALLOWED_HOSTS tidak boleh '*'. Tetapkan domain sebenar apabila DJANGO_DEBUG=0."
        )
    SECURE_SSL_REDIRECT = os.environ.get("DJANGO_SECURE_SSL_REDIRECT", "1") == "1"
    SECURE_HSTS_SECONDS = int(os.environ.get("DJANGO_SECURE_HSTS_SECONDS", "31536000"))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
