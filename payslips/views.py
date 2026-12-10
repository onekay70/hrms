from datetime import date

from django.apps import apps
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render

from hrcommon.utils import employee_for_user, is_hr
from . import services


def Payroll():
    return apps.get_model("core", "Payroll")


def parse_month(request):
    try:
        year, month = (int(x) for x in request.GET.get("month", "").split("-"))
        return date(year, month, 1)
    except (ValueError, TypeError):
        today = date.today()
        return date(today.year, today.month, 1)


@login_required
def hr_list(request):
    if not is_hr(request.user):
        return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    month = parse_month(request)
    rows = Payroll().objects.filter(month__year=month.year, month__month=month.month).select_related("employee")
    return render(request, "payslips/hr_list.html", {"rows": rows, "month": month})


@login_required
def send_one(request, pk):
    if not is_hr(request.user):
        return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    payroll = get_object_or_404(Payroll().objects.select_related("employee"), pk=pk)
    if request.method == "POST":
        ok, error = services.send_payslip(payroll, request.user)
        messages.success(request, "Slip gaji dihantar.") if ok else messages.error(request, f"Gagal: {error}")
    return redirect(f"/payslips/?month={payroll.month:%Y-%m}")


@login_required
def send_all(request):
    if not is_hr(request.user):
        return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    month = parse_month(request)
    if request.method == "POST":
        sent, failed = 0, []
        for p in Payroll().objects.filter(month__year=month.year, month__month=month.month).select_related("employee"):
            ok, error = services.send_payslip(p, request.user)
            if ok:
                sent += 1
            else:
                failed.append(f"{getattr(p.employee, 'full_name', p.employee)}: {error}")
        messages.success(request, f"{sent} slip gaji dihantar.")
        if failed:
            messages.error(request, "Gagal: " + "; ".join(failed[:10]) + (" ..." if len(failed) > 10 else ""))
    return redirect(f"/payslips/?month={month:%Y-%m}")


@login_required
def my_list(request):
    employee = employee_for_user(request.user)
    rows = []
    if employee:
        qs = Payroll().objects.filter(employee=employee)
        if "status" in {f.name for f in Payroll()._meta.get_fields()}:
            qs = qs.exclude(status__in=["draft", "pending"])
        rows = qs.order_by("-month")
    return render(request, "payslips/my_list.html", {"rows": rows, "linked": bool(employee)})


@login_required
def pdf_view(request, pk):
    payroll = get_object_or_404(Payroll().objects.select_related("employee"), pk=pk)
    if not is_hr(request.user):
        employee = employee_for_user(request.user)
        if not employee or payroll.employee_id != employee.pk:
            return HttpResponseForbidden("Anda tiada akses kepada slip gaji ini.")
    response = HttpResponse(services.pdf_for(payroll), content_type="application/pdf")
    response["Content-Disposition"] = f'inline; filename="slip_gaji_{payroll.month:%Y_%m}.pdf"'
    return response
