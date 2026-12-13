import re

LEVELS = {"employee": 0, "manager": 1, "hr": 2}
LEVEL_LABELS = {"employee": "Pekerja", "manager": "Manager", "hr": "HR"}
BASE_GROUPS = {"hr": "HR Admin", "manager": "Manager", "employee": "Employee"}

MODULES = [
    {"code": "dashboard", "label": "Dashboard", "min_level": "manager"},
    {"code": "employee_list", "label": "Senarai Pekerja", "min_level": "manager"},
    {"code": "employee_records", "label": "Rekod Pekerja (butiran, tambah, ubah)", "min_level": "hr"},
    {"code": "departments", "label": "Jabatan", "min_level": "hr"},
    {"code": "attendance", "label": "Kehadiran", "min_level": "hr"},
    {"code": "annual_leave", "label": "Kelayakan Cuti Tahunan dan Bawa Hadapan", "min_level": "hr"},
    {"code": "leave_approval", "label": "Kelulusan Cuti (termasuk cuti khas)", "min_level": "manager"},
    {"code": "claims_approval", "label": "Kelulusan Claim", "min_level": "manager"},
    {"code": "payroll", "label": "Payroll", "min_level": "hr"},
    {"code": "payslips", "label": "Slip Gaji (HR)", "min_level": "hr"},
    {"code": "statutory", "label": "Fail Statutori (KWSP, PERKESO, LHDN, bank)", "min_level": "hr"},
    {"code": "bulkimport", "label": "Import Pukal", "min_level": "hr"},
    {"code": "bonus", "label": "Bonus dan Insentif", "min_level": "hr"},
    {"code": "documents", "label": "Dokumen Pekerja", "min_level": "hr"},
    {"code": "onboarding", "label": "Onboarding", "min_level": "hr"},
    {"code": "offboarding", "label": "Offboarding", "min_level": "hr"},
    {"code": "appraisal_team", "label": "Penilaian Prestasi (pasukan)", "min_level": "manager"},
    {"code": "appraisal_admin", "label": "Penilaian Prestasi (pentadbiran)", "min_level": "hr"},
    {"code": "reports", "label": "Laporan HR", "min_level": "hr"},
    {"code": "audit", "label": "Audit Log dan Tadbir Urus", "min_level": "hr"},
]
MODULE_MAP = {m["code"]: m for m in MODULES}

SELF_SERVICE = ("/ess/", "/documents/my/", "/onboarding/my/", "/offboarding/my/", "/appraisals/my/",
                "/payslips/my/", "/notifications/", "/leave/my/")
# Laluan dokumen milik sendiri. View menyemak pemilikan dan dokumen sulit sendiri.
SELF_PATTERNS = (
    r"^/documents/\d+/(download|sign)/$",
    r"^/documents/versions/\d+/download/$",
)
EXEMPT = ("/login/", "/logout/", "/theme/", "/lupa-kata-laluan/", "/set-semula/",
          "/static/", "/media/", "/rbac/")
EXACT_RULES = {"/": "dashboard", "/dashboard/": "dashboard", "/employees/": "employee_list"}
PREFIX_RULES = [
    ("/employees/", "employee_records"), ("/departments/", "departments"), ("/attendance/", "attendance"),
    ("/annual-leave/", "annual_leave"), ("/leave/", "leave_approval"), ("/leaves/", "leave_approval"),
    ("/leave/carry-forward/", "annual_leave"),
    ("/claims/", "claims_approval"), ("/claim/", "claims_approval"), ("/payroll/", "payroll"), ("/bonuses/", "bonus"),
    ("/payslips/", "payslips"), ("/statutory/", "statutory"), ("/import/", "bulkimport"),
    ("/documents/", "documents"), ("/onboarding/", "onboarding"), ("/offboarding/", "offboarding"),
    ("/appraisals/team/", "appraisal_team"), ("/appraisals/", "appraisal_admin"), ("/reports/", "reports"),
    ("/governance/", "audit"), ("/audit/", "audit"),
]


def match(path):
    """Return ("exempt"|"self"|"module"|"unmapped", module_code or None)."""
    if any(path.startswith(p) for p in SELF_SERVICE):
        return "self", None
    if any(re.match(p, path) for p in SELF_PATTERNS):
        return "self", None
    if any(path.startswith(p) for p in EXEMPT):
        return "exempt", None
    if path in EXACT_RULES:
        return "module", EXACT_RULES[path]
    best = None
    for prefix, code in PREFIX_RULES:
        if path.startswith(prefix) and (best is None or len(prefix) > len(best[0])):
            best = (prefix, code)
    return ("module", best[1]) if best else ("unmapped", None)


def _all(access, max_level="hr"):
    return {m["code"]: access for m in MODULES if LEVELS[m["min_level"]] <= LEVELS[max_level]}


def _except(base, *codes):
    return {k: v for k, v in base.items() if k not in codes}


DEFAULT_ROLES = [
    {"name": "HR Admin", "level": "hr", "system": True, "description": "Akses penuh kepada semua modul HR.", "perms": _all("manage")},
    {"name": "Manager", "level": "manager", "system": True, "description": "Pengurus jabatan: kelulusan dan penilaian pasukan.",
     "perms": {"dashboard": "view", "employee_list": "view", "leave_approval": "manage", "claims_approval": "manage", "appraisal_team": "manage"}},
    {"name": "Employee", "level": "employee", "system": True, "description": "Pekerja biasa: hanya portal pekerja (ESS).", "perms": {}},
    {"name": "Payroll Officer", "level": "hr", "system": False, "description": "Urus payroll, bonus, claim, slip gaji dan fail statutori.",
     "perms": {"dashboard": "view", "employee_list": "view", "employee_records": "view", "payroll": "manage", "bonus": "manage",
               "claims_approval": "manage", "payslips": "manage", "statutory": "manage", "reports": "view"}},
    {"name": "HR Executive", "level": "hr", "system": False, "description": "Operasi HR harian tanpa payroll, bonus, statutori, laporan kos dan audit.",
     "perms": _except(_all("manage"), "payroll", "bonus", "reports", "audit", "payslips", "statutory")},
    {"name": "Auditor (Baca Sahaja)", "level": "hr", "system": False, "description": "Boleh melihat semua modul tetapi tidak boleh mengubah.",
     "perms": _all("view")},
]
