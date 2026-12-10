from collections import defaultdict
from datetime import date
from decimal import Decimal

from django.apps import apps
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render

from hrcommon.utils import dec, digits, is_hr
from . import builders as b
from .forms import CompanyForm, EmployeeStatutoryForm
from .models import CompanyStatutory, EmployeeStatutory

KINDS = ("epf", "perkeso", "cp39", "bank")

COMPANY_FIELDS = [
    ("company_name", "Nama syarikat"),
    ("epf_employer_no", "No. majikan KWSP"),
    ("perkeso_employer_code", "Kod majikan PERKESO"),
    ("lhdn_employer_no", "No. majikan LHDN"),
    ("mycoid_ssm", "No. MyCoID/SSM"),
]


def hr_only(view):
    @login_required
    def wrapper(request, *args, **kwargs):
        if not is_hr(request.user):
            return HttpResponseForbidden("Akses hanya untuk HR Admin.")
        return view(request, *args, **kwargs)
    wrapper.__name__ = view.__name__
    return wrapper


def parse_month(request):
    raw = request.GET.get("month", "")
    try:
        year, month = (int(x) for x in raw.split("-"))
        return date(year, month, 1)
    except (ValueError, TypeError):
        today = date.today()
        return date(today.year, today.month, 1)


def payrolls_for(month):
    Payroll = apps.get_model("core", "Payroll")
    return list(Payroll.objects.filter(month__year=month.year, month__month=month.month).select_related("employee"))


def wages_of(p):
    gross = getattr(p, "gross_pay", None)
    if gross is not None:
        return dec(p, "gross_pay")
    return sum((dec(p, f) for f in ("basic_salary", "allowance", "overtime", "bonus")), Decimal("0"))


def info_for(employee):
    return EmployeeStatutory.objects.filter(employee=employee).first()


def is_foreign_info(info):
    """Pekerja asing: ditanda sebagai asing, atau ada pasport tanpa No. KP."""
    return bool(info.is_foreign or (info.passport_no and not info.ic_no))


def problems(info):
    """Kod masalah satu rekod statutori. Satu sumber peraturan untuk senarai semak dan muat turun."""
    if info is None:
        return ["no_record"]
    codes = []
    if is_foreign_info(info):
        if not info.passport_no:
            codes.append("passport")
        if not info.country_code:
            codes.append("country_code")
        if not info.socso_foreign_no:
            codes.append("socso_foreign")
    elif len(digits(info.ic_no)) != 12:
        codes.append("ic_no")
    if not info.epf_member_no:
        codes.append("epf_member")
    if not info.tax_ref_no:
        codes.append("tax_ref")
    if not info.bank_account_no:
        codes.append("bank_account")
    return codes


# label: teks senarai semak untuk HR. kinds: fail yang terjejas (kosong = semak sahaja).
# message: mesej pada halaman fail statutori. warning: amaran, tidak menyekat muat turun.
PROBLEMS = {
    "no_record": {"label": "maklumat statutori belum diisi", "kinds": KINDS,
                  "message": "maklumat statutori belum diisi.", "warning": False},
    "passport": {"label": "No. pasport", "kinds": ("cp39",),
                 "message": "No. pasport tiada.", "warning": False},
    "country_code": {"label": "Kod negara (2 huruf)", "kinds": (), "message": "", "warning": False},
    "socso_foreign": {"label": "No. SSFW PERKESO", "kinds": ("perkeso",),
                      "message": "No. SSFW PERKESO tiada.", "warning": False},
    "ic_no": {"label": "No. KP (12 digit)", "kinds": ("perkeso", "cp39"),
              "message": "No. KP mesti 12 digit.", "warning": False},
    "epf_member": {"label": "No. ahli KWSP", "kinds": ("epf",),
                   "message": "No. ahli KWSP kosong (amaran).", "warning": True},
    "tax_ref": {"label": "No. rujukan cukai", "kinds": (), "message": "", "warning": False},
    "bank_account": {"label": "No. akaun bank", "kinds": ("bank",),
                     "message": "No. akaun bank tiada.", "warning": False},
}


def missing_info(info):
    """Senarai medan yang HR perlu isi, untuk paparan senarai semak."""
    return [PROBLEMS[code]["label"] for code in problems(info)]


def default_info(employee):
    """Rekod statutori baru dengan nilai lalai daripada data pekerja."""
    return EmployeeStatutory(
        employee=employee,
        bank_name=(employee.bank_name or "")[:60],
        bank_account_no=(employee.bank_account_no or "")[:30],
        is_foreign=employee.is_foreign_worker,
    )


def collect_issues(payrolls, company):
    """Return {kind: {payroll_id: [mesej]}} dan senarai ralat syarikat per kind."""
    issues = {k: defaultdict(list) for k in KINDS}
    company_errors = {k: [] for k in KINDS}
    if not company.perkeso_employer_code:
        company_errors["perkeso"].append("Kod majikan PERKESO tiada.")
    if not digits(company.lhdn_employer_no):
        company_errors["cp39"].append("No. majikan LHDN tiada.")
    for p in payrolls:
        e, info = p.employee, info_for(p.employee)
        name = getattr(e, "full_name", str(e))
        for code in problems(info):
            meta = PROBLEMS[code]
            for kind in meta["kinds"]:
                issues[kind][p.pk].append(f"{name}: {meta['message']}")
    return issues, company_errors


def is_blocking(message):
    return not message.endswith("(amaran).")


@hr_only
def home(request):
    month = parse_month(request)
    company = CompanyStatutory.load()
    payrolls = payrolls_for(month)
    issues, company_errors = collect_issues(payrolls, company)
    summary = {}
    for k in KINDS:
        blocking = [m for msgs in issues[k].values() for m in msgs if is_blocking(m)] + company_errors[k]
        warnings = [m for msgs in issues[k].values() for m in msgs if not is_blocking(m)]
        summary[k] = {"blocking": blocking, "warnings": warnings, "ready": bool(payrolls) and not blocking}
    has_skbbk = any(hasattr(p, "skbbk_employee") for p in payrolls)
    company_checklist = [{"label": label, "ok": bool(getattr(company, field))} for field, label in COMPANY_FIELDS]
    missing_rows = []
    for p in payrolls:
        gaps = missing_info(info_for(p.employee))
        if gaps:
            missing_rows.append({"employee": p.employee, "gaps": gaps})
    return render(request, "statutory/home.html", {
        "month": month, "payrolls": payrolls, "summary": summary, "has_skbbk": has_skbbk,
        "company_checklist": company_checklist, "missing_rows": missing_rows,
        "company_ok": all(item["ok"] for item in company_checklist),
        "labels": {"epf": "KWSP (e-Caruman CSV)", "perkeso": "PERKESO (teks gabungan)", "cp39": "LHDN (CP39 / e-PCB)", "bank": "Bank (gaji bersih)"},
    })


@hr_only
def company_edit(request):
    company = CompanyStatutory.load()
    form = CompanyForm(request.POST or None, instance=company)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Maklumat syarikat disimpan.")
        return redirect("statutory:home")
    return render(request, "statutory/form.html", {"form": form, "title": "Maklumat Statutori Syarikat"})


@hr_only
def employee_list(request):
    Employee = apps.get_model("core", "Employee")
    rows, incomplete = [], 0
    for e in Employee.objects.filter(status__in=["active", "probation"]):
        info = info_for(e)
        gaps = missing_info(info)
        if gaps:
            incomplete += 1
        rows.append({"employee": e, "info": info, "complete": not gaps, "gaps": gaps})
    return render(request, "statutory/employee_list.html", {"rows": rows, "incomplete": incomplete, "total": len(rows)})


@hr_only
def fill_defaults(request):
    """Cipta rekod statutori yang tiada, dengan nilai lalai daripada data pekerja."""
    if request.method != "POST":
        return redirect("statutory:employee_list")
    Employee = apps.get_model("core", "Employee")
    existing = set(EmployeeStatutory.objects.values_list("employee_id", flat=True))
    created = 0
    for employee in Employee.objects.filter(status__in=["active", "probation"]):
        if employee.pk in existing:
            continue
        default_info(employee).save()
        created += 1
    if created:
        messages.success(request, f"{created} rekod dicipta dengan nilai lalai (bank dan status pekerja asing). "
                                  "Lengkapkan No. KP, KWSP, cukai dan bank.")
    else:
        messages.info(request, "Semua pekerja sudah ada rekod statutori.")
    return redirect("statutory:employee_list")


@hr_only
def employee_edit(request, employee_id):
    Employee = apps.get_model("core", "Employee")
    employee = get_object_or_404(Employee, pk=employee_id)
    info = info_for(employee) or default_info(employee)
    form = EmployeeStatutoryForm(request.POST or None, instance=info)
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False)
        obj.employee = employee
        obj.save()
        messages.success(request, "Maklumat pekerja disimpan.")
        return redirect("statutory:employee_list")
    return render(request, "statutory/form.html", {"form": form, "title": f"Maklumat Statutori: {employee}"})


def _response(content, filename, content_type):
    response = HttpResponse(content, content_type=content_type)
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


@hr_only
def download(request, kind):
    if kind not in KINDS:
        return redirect("statutory:home")
    month = parse_month(request)
    company = CompanyStatutory.load()
    payrolls = payrolls_for(month)
    issues, company_errors = collect_issues(payrolls, company)
    blocking = [m for msgs in issues[kind].values() for m in msgs if is_blocking(m)] + company_errors[kind]
    if not payrolls or blocking:
        messages.error(request, "Fail tidak dijana. Betulkan masalah yang disenaraikan.")
        return redirect(f"/statutory/?month={month:%Y-%m}")
    tag = f"{month:%Y-%m}"
    try:
        if kind == "epf":
            rows = []
            for p in payrolls:
                if dec(p, "epf_employer") + dec(p, "epf_employee") <= 0:
                    continue
                i = info_for(p.employee)
                rows.append((i.epf_member_no, i.ic_no or i.passport_no, getattr(p.employee, "full_name", str(p.employee)),
                             wages_of(p), dec(p, "epf_employer"), dec(p, "epf_employee")))
            return _response(b.epf_csv(rows, header=request.GET.get("header") == "1"), f"kwsp_{tag}.csv", "text/csv")
        if kind == "perkeso":
            lines = []
            for p in payrolls:
                if dec(p, "socso_employer") + dec(p, "socso_employee") + dec(p, "eis_employer") + dec(p, "eis_employee") <= 0:
                    continue
                i = info_for(p.employee)
                foreign = is_foreign_info(i)
                ident = i.socso_foreign_no if foreign else digits(i.ic_no)
                skbbk = dec(p, "skbbk_employee") if hasattr(p, "skbbk_employee") else None
                lines.append(b.perkeso_line(company.perkeso_employer_code, company.mycoid_ssm, ident,
                                            getattr(p.employee, "full_name", str(p.employee)), month.month, month.year,
                                            wages_of(p), dec(p, "socso_employer"), dec(p, "socso_employee"),
                                            dec(p, "eis_employer"), dec(p, "eis_employee"), skbbk))
            return _response("\r\n".join(lines) + "\r\n", f"perkeso_{tag}.txt", "text/plain")
        if kind == "cp39":
            details, total = [], Decimal("0")
            for p in payrolls:
                mtd = dec(p, "pcb")
                if mtd <= 0:
                    continue
                i = info_for(p.employee)
                foreign = is_foreign_info(i)
                total += mtd
                details.append(b.cp39_detail(i.tax_ref_no, i.tax_wife_code, getattr(p.employee, "full_name", str(p.employee)),
                                             "" if foreign else i.ic_no, i.passport_no if foreign else "",
                                             i.country_code if foreign else "", mtd, 0, getattr(p.employee, "emp_no", "")))
            hq = company.lhdn_hq_no or company.lhdn_employer_no
            header = b.cp39_header(hq, company.lhdn_employer_no, month.year, month.month, total, len(details))
            return _response("\r\n".join([header] + details) + "\r\n", b.cp39_filename(company.lhdn_employer_no, month.year, month.month), "text/plain")
        label, builder = b.BANK_FORMATS.get(company.bank_format, b.BANK_FORMATS["generic"])
        rows = []
        for p in payrolls:
            net = dec(p, "net_pay")
            if net <= 0:
                continue
            i = info_for(p.employee)
            rows.append((i.bank_name, i.bank_account_no, getattr(p.employee, "full_name", str(p.employee)), net, f"GAJI {month:%m/%Y}"))
        return _response(builder(rows), f"bank_{tag}.csv", "text/csv")
    except b.BuildError as exc:
        messages.error(request, f"Fail tidak dijana: {exc}")
        return redirect(f"/statutory/?month={tag}")
