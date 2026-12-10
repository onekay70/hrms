import csv
from datetime import date
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, HttpResponseForbidden, Http404
from django.shortcuts import render
from core.models import Employee
from governance.models import AuditLog
from . import services as s


def is_hr(user):
    return user.is_superuser or user.groups.filter(name="HR Admin").exists()


def get_year(request):
    try:
        year = int(request.GET.get("year", date.today().year))
    except ValueError:
        year = date.today().year
    return year if 2000 <= year <= 2100 else date.today().year


@login_required
def dashboard(request):
    if not is_hr(request.user):
        return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    year = get_year(request)
    today = date.today()
    payroll_rows = s.payroll_monthly(year)
    total_cost = sum(r["total_cost"] for r in payroll_rows)
    turnover = s.turnover(year)
    active = s.active_employees()
    context = {
        "year": year, "years": range(today.year - 4, today.year + 1),
        "headcount": active.count(),
        "probation": active.filter(status="probation").count(),
        "joiners": Employee.objects.filter(hire_date__year=year).count(),
        "turnover": turnover,
        "total_cost": total_cost,
        "avg_cost": round(total_cost / len(payroll_rows), 2) if payroll_rows else 0,
        "by_department": s.headcount_by_department(),
        "tenure": s.tenure_bands(),
        "movement": s.movement(year),
        "payroll_rows": payroll_rows,
        "cost_by_department": s.payroll_by_department(year),
        "leave": s.leave_summary(year),
        "claims": s.claims_summary(year),
        "bonus": s.bonus_summary(year),
        "appraisals": s.appraisal_summary(),
    }
    return render(request, "reports/dashboard.html", context)


@login_required
def export(request, name):
    if not is_hr(request.user):
        return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    year = get_year(request)
    data = s.export_dataset(name, year)
    if data is None:
        raise Http404("Laporan tidak dijumpai.")
    headers, rows = data
    AuditLog.objects.create(
        user=request.user, action="create", model_name="Eksport Laporan",
        description=f"{name} ({year})", ip_address=request.META.get("REMOTE_ADDR"),
    )
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="laporan_{name}_{year}.csv"'
    response.write("\ufeff")
    writer = csv.writer(response)
    writer.writerow(headers)
    writer.writerows(rows)
    return response
