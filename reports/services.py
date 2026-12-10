import calendar
from collections import defaultdict
from datetime import date
from decimal import Decimal
from django.db.models import Q, Sum, Count
from core.models import Employee, Department, LeaveRequest, Payroll, Claim, Bonus
from offboarding.models import OffboardingCase
from appraisals.models import Appraisal

ZERO = Decimal("0")
RATINGS = ["Cemerlang", "Melebihi Jangkaan", "Memenuhi Jangkaan", "Perlu Penambahbaikan", "Tidak Memuaskan"]


def with_pct(rows, key="value"):
    peak = max([r[key] for r in rows], default=0) or 1
    for r in rows:
        r["pct"] = round(float(r[key]) * 100 / float(peak))
    return rows


def active_employees():
    return Employee.objects.filter(status__in=["active", "probation"])


def headcount_on(day):
    cases = OffboardingCase.objects.exclude(status="cancelled")
    with_case = set(cases.values_list("employee_id", flat=True))
    left = set(cases.filter(last_working_day__lte=day).values_list("employee_id", flat=True))
    qs = Employee.objects.filter(hire_date__lte=day).exclude(id__in=left)
    return qs.exclude(Q(status="resigned") & ~Q(id__in=with_case)).count()


def headcount_by_department():
    rows = []
    for d in Department.objects.all():
        rows.append({"label": d.name, "value": active_employees().filter(department=d).count()})
    none_count = active_employees().filter(department__isnull=True).count()
    if none_count:
        rows.append({"label": "Tiada jabatan", "value": none_count})
    return with_pct(sorted(rows, key=lambda r: -r["value"]))


def tenure_bands():
    bands = {"Kurang 1 tahun": 0, "1 - 3 tahun": 0, "3 - 5 tahun": 0, "Lebih 5 tahun": 0}
    for e in active_employees():
        y = e.years_of_service
        key = "Kurang 1 tahun" if y < 1 else "1 - 3 tahun" if y < 3 else "3 - 5 tahun" if y < 5 else "Lebih 5 tahun"
        bands[key] += 1
    return with_pct([{"label": k, "value": v} for k, v in bands.items()])


def movement(year):
    today = date.today()
    last_month = today.month if year == today.year else 12 if year < today.year else 0
    cases = OffboardingCase.objects.exclude(status="cancelled")
    rows = []
    for m in range(1, last_month + 1):
        end = date(year, m, calendar.monthrange(year, m)[1])
        rows.append({
            "month": f"{year}-{m:02d}",
            "joiners": Employee.objects.filter(hire_date__year=year, hire_date__month=m).count(),
            "leavers": cases.filter(last_working_day__year=year, last_working_day__month=m).count(),
            "headcount": headcount_on(min(end, today)),
        })
    return rows


def turnover(year):
    today = date.today()
    cases = OffboardingCase.objects.exclude(status="cancelled").filter(last_working_day__year=year)
    leavers = cases.count()
    start = headcount_on(date(year - 1, 12, 31))
    end = headcount_on(min(date(year, 12, 31), today))
    avg = (start + end) / 2 if (start + end) else 0
    rate = round(leavers * 100 / avg, 1) if avg else 0
    reasons = [{"label": dict(OffboardingCase.REASON_CHOICES).get(r["reason"], r["reason"]), "value": r["n"]}
               for r in cases.values("reason").annotate(n=Count("id")).order_by("-n")]
    return {"leavers": leavers, "start": start, "end": end, "average": round(avg, 1), "rate": rate, "reasons": with_pct(reasons)}


def payroll_monthly(year):
    rows = []
    for m in range(1, 13):
        qs = Payroll.objects.filter(month=date(year, m, 1))
        if not qs.exists():
            continue
        a = qs.aggregate(b=Sum("basic_salary"), al=Sum("allowance"), ot=Sum("overtime"), bo=Sum("bonus"), cl=Sum("claim_reimbursement"),
                         epf=Sum("epf_employer"), so=Sum("socso_employer"), eis=Sum("eis_employer"), pcb=Sum("pcb"), net=Sum("net_pay"))
        v = {k: (x or ZERO) for k, x in a.items()}
        gross = v["b"] + v["al"] + v["ot"] + v["bo"]
        employer = v["epf"] + v["so"] + v["eis"]
        rows.append({"month": f"{year}-{m:02d}", "employees": qs.count(), "gross": gross, "bonus": v["bo"], "claims": v["cl"],
                     "employer": employer, "pcb": v["pcb"], "net": v["net"], "total_cost": gross + employer + v["cl"]})
    return rows


def payroll_by_department(year):
    totals = defaultdict(lambda: ZERO)
    for p in Payroll.objects.filter(month__year=year).select_related("employee__department"):
        name = p.employee.department.name if p.employee.department else "Tiada jabatan"
        totals[name] += p.gross_pay + p.epf_employer + p.socso_employer + p.eis_employer
    return with_pct(sorted([{"label": k, "value": v} for k, v in totals.items()], key=lambda r: -r["value"]))


def leave_summary(year):
    totals = defaultdict(int)
    labels = dict(LeaveRequest.LEAVE_TYPES)
    for l in LeaveRequest.objects.filter(status="approved", start_date__year=year):
        totals[labels.get(l.leave_type, l.leave_type)] += l.total_days
    return with_pct(sorted([{"label": k, "value": v} for k, v in totals.items()], key=lambda r: -r["value"]))


def claims_summary(year):
    qs = Claim.objects.filter(status__in=["approved", "paid"], claim_date__year=year)
    rows = [{"label": r["claim_type__name"], "value": r["total"] or ZERO, "count": r["n"]}
            for r in qs.values("claim_type__name").annotate(total=Sum("amount"), n=Count("id")).order_by("-total")]
    return with_pct(rows)


def bonus_summary(year):
    labels = dict(Bonus.TYPE_CHOICES)
    qs = Bonus.objects.filter(status__in=["approved", "paid"], period__year=year)
    rows = [{"label": labels.get(r["bonus_type"], r["bonus_type"]), "value": r["total"] or ZERO, "count": r["n"]}
            for r in qs.values("bonus_type").annotate(total=Sum("amount"), n=Count("id")).order_by("-total")]
    return with_pct(rows)


def appraisal_summary():
    rows = []
    for a in Appraisal.objects.filter(status="completed").values("cycle__id", "cycle__name").distinct().order_by("-cycle__id")[:5]:
        items = Appraisal.objects.filter(status="completed", cycle_id=a["cycle__id"])
        scores = [i.overall_score for i in items if i.overall_score is not None]
        avg = round(sum(scores) / len(scores), 2) if scores else 0
        dist = [{"label": r, "value": items.filter(rating=r).count()} for r in RATINGS]
        rows.append({"cycle": a["cycle__name"], "count": items.count(), "average": avg, "distribution": with_pct(dist)})
    return rows


def export_dataset(name, year):
    if name == "employees":
        headers = ["No Pekerja", "Nama", "Jabatan", "Jawatan", "Tarikh Masuk", "Status", "Tempoh Perkhidmatan (tahun)"]
        rows = [[e.emp_no, e.full_name, e.department.name if e.department else "", e.job_title, e.hire_date, e.get_status_display(), round(e.years_of_service, 1)]
                for e in Employee.objects.select_related("department")]
    elif name == "movement":
        headers = ["Bulan", "Pekerja Baru", "Pekerja Keluar", "Headcount Hujung Bulan"]
        rows = [[r["month"], r["joiners"], r["leavers"], r["headcount"]] for r in movement(year)]
    elif name == "payroll":
        headers = ["Bulan", "Bilangan Pekerja", "Gaji Kasar", "Bonus", "Claim", "Caruman Majikan", "PCB", "Gaji Bersih", "Jumlah Kos Majikan"]
        rows = [[r["month"], r["employees"], r["gross"], r["bonus"], r["claims"], r["employer"], r["pcb"], r["net"], r["total_cost"]] for r in payroll_monthly(year)]
    elif name == "leave":
        headers = ["Jenis Cuti", "Jumlah Hari Diluluskan"]
        rows = [[r["label"], r["value"]] for r in leave_summary(year)]
    elif name == "claims":
        headers = ["Jenis Claim", "Bilangan", "Jumlah (RM)"]
        rows = [[r["label"], r["count"], r["value"]] for r in claims_summary(year)]
    else:
        return None
    return headers, rows
