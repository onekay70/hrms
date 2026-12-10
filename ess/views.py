from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect, get_object_or_404
from core.models import Payroll
from .models import EmployeeProfile
from .forms import EssLeaveForm, EssClaimForm


def get_profile(request):
    return EmployeeProfile.objects.select_related("employee", "employee__department").filter(user=request.user).first()


def require_profile(request):
    profile = get_profile(request)
    if not profile:
        return None, render(request, "ess/not_linked.html")
    return profile, None


@login_required
def dashboard(request):
    profile, response = require_profile(request)
    if response:
        return response
    employee = profile.employee
    return render(request, "ess/dashboard.html", {
        "profile": profile,
        "employee": employee,
        "payslips": Payroll.objects.filter(employee=employee).order_by("-month")[:3],
        "claims": employee.claims.all()[:5],
        "bonuses": employee.bonuses.all()[:5],
        "pending_claims": employee.claims.filter(status="pending").count(),
    })


@login_required
def leave_list(request):
    profile, response = require_profile(request)
    if response:
        return response
    employee = profile.employee
    form = EssLeaveForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        leave = form.save(commit=False)
        leave.employee = employee
        leave.status = "pending"
        leave.save()
        messages.success(request, "Permohonan cuti berjaya dihantar.")
        return redirect("ess:leave_list")
    leaves = employee.leave_requests.all()
    return render(request, "ess/leave_list.html", {
        "profile": profile, "employee": employee, "form": form, "leaves": leaves,
    })


@login_required
def claim_list(request):
    profile, response = require_profile(request)
    if response:
        return response
    employee = profile.employee
    form = EssClaimForm(request.POST or None, request.FILES or None, employee=employee)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Claim berjaya dihantar.")
        return redirect("ess:claim_list")
    claims = employee.claims.select_related("claim_type").all()
    return render(request, "ess/claim_list.html", {
        "profile": profile, "employee": employee, "form": form, "claims": claims,
    })


@login_required
def payslip_list(request):
    profile, response = require_profile(request)
    if response:
        return response
    payrolls = Payroll.objects.filter(employee=profile.employee).order_by("-month")
    return render(request, "ess/payslip_list.html", {"profile": profile, "employee": profile.employee, "payrolls": payrolls})


@login_required
def payslip_detail(request, pk):
    profile, response = require_profile(request)
    if response:
        return response
    payroll = get_object_or_404(Payroll, pk=pk, employee=profile.employee)
    return render(request, "ess/payslip_detail.html", {"profile": profile, "payroll": payroll})


@login_required
def bonus_list(request):
    profile, response = require_profile(request)
    if response:
        return response
    bonuses = profile.employee.bonuses.all()
    return render(request, "ess/bonus_list.html", {"profile": profile, "employee": profile.employee, "bonuses": bonuses})


@login_required
def profile(request):
    profile, response = require_profile(request)
    if response:
        return response
    return render(request, "ess/profile.html", {"profile": profile, "employee": profile.employee})
