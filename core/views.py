import csv
import logging
from datetime import date, datetime
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, PasswordResetConfirmView, PasswordResetView
from django.db.models import Count, F, Sum
from django.http import HttpResponse, HttpResponseBadRequest, HttpResponseForbidden
import json
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_POST
from .models import Department, Employee, LeaveRequest, Attendance, Payroll, Claim, Bonus, UserPreference
from .forms import DepartmentForm, EmployeeForm, LeaveRequestForm, AttendanceForm, PayrollGenerateForm, PayrollEditForm, ClaimForm, BonusForm
from .login_throttle import (
    ip_peminta, kosongkan_gagal, minit_sekatan, minit_sekatan_confirm,
    minit_sekatan_reset, rekod_confirm, rekod_gagal, rekod_reset,
)
from .payroll import calculate_payroll
from ess.models import EmployeeProfile
from governance.models import AuditLog, DepartmentManager

logger = logging.getLogger(__name__)


def has_admin_access(user):
    """Staf yang ada sekurang-kurangnya satu kebenaran admin."""
    return bool(user.is_staff and user.get_all_permissions())


class HrmsLoginView(LoginView):
    """Staf dengan akses admin masuk ke /admin/; pengguna lain ke dashboard."""
    template_name = "core/login.html"
    redirect_authenticated_user = True

    def get_success_url(self):
        # Elak gelung bila ?next= menunjuk kembali ke halaman log masuk.
        url = self.get_redirect_url()
        if url and url != self.request.path:
            return url
        return "/admin/" if has_admin_access(self.request.user) else reverse("dashboard")

    def post(self, request, *args, **kwargs):
        # Sekat sebelum semak kata laluan, supaya cubaan teka berhenti di sini.
        minit = minit_sekatan(request)
        if minit:
            form = self.get_form()
            return self.render_to_response(
                self.get_context_data(form=form, sekat_minit=minit), status=429
            )
        return super().post(request, *args, **kwargs)

    def form_invalid(self, form):
        rekod_gagal(self.request)
        return super().form_invalid(form)

    def form_valid(self, form):
        kosongkan_gagal(self.request)
        return super().form_valid(form)


class HrmsPasswordResetView(PasswordResetView):
    """Hantar pautan set semula, dengan had permintaan bagi setiap IP."""
    template_name = "core/password_reset_form.html"
    email_template_name = "core/password_reset_email.txt"
    subject_template_name = "core/password_reset_subject.txt"
    success_url = reverse_lazy("password_reset_done")

    def post(self, request, *args, **kwargs):
        minit = minit_sekatan_reset(request)
        if minit:
            form = self.get_form()
            return self.render_to_response(
                self.get_context_data(form=form, sekat_minit=minit), status=429
            )
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        rekod_reset(self.request)
        try:
            AuditLog.objects.create(
                user=None,
                action="create",
                model_name="Permintaan Set Semula Kata Laluan",
                description=f"E-mel: {form.cleaned_data.get('email', '')}",
                ip_address=ip_peminta(self.request),
            )
        except Exception:
            logger.exception("Gagal simpan AuditLog untuk set semula kata laluan")
        return super().form_valid(form)


class HrmsPasswordResetConfirmView(PasswordResetConfirmView):
    """Tetapkan kata laluan baharu, dengan had cubaan bagi setiap IP."""
    template_name = "core/password_reset_confirm.html"

    def post(self, request, *args, **kwargs):
        minit = minit_sekatan_confirm(request)
        if minit:
            form = self.get_form()
            return self.render_to_response(
                self.get_context_data(form=form, sekat_minit=minit), status=429
            )
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        rekod_confirm(self.request)
        return super().form_valid(form)


@login_required
@require_POST
def theme_save(request):
    """Simpan tema pilihan pengguna pada akaun supaya kekal merentas peranti."""
    theme = request.POST.get("theme", "")
    if theme not in ("cerah", "gelap"):
        return HttpResponseBadRequest("Tema tidak sah.")
    UserPreference.objects.update_or_create(user=request.user, defaults={"theme": theme})
    return HttpResponse(status=204)


def payroll_ytd(employee, month, exclude_pk=None):
    """Jumlah terkumpul tahun berjalan sebelum bulan payroll ini, untuk PCB automatik."""
    qs = Payroll.objects.filter(employee=employee, month__year=month.year, month__lt=month)
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)
    totals = qs.aggregate(
        gross=Sum(F("basic_salary") + F("allowance") + F("overtime") + F("bonus")),
        epf=Sum("epf_employee"), pcb=Sum("pcb"), lp=Sum("unpaid_leave_deduction"),
    )
    return {key: value or 0 for key, value in totals.items()}


def is_hr(user):
    return user.is_superuser or user.groups.filter(name="HR Admin").exists()


def managed_department_ids(user):
    return DepartmentManager.objects.filter(manager=user).values_list("department_id", flat=True)


def can_review_employee(user, employee):
    if is_hr(user):
        return True
    if not employee.department_id:
        return False
    return DepartmentManager.objects.filter(manager=user, department_id=employee.department_id).exists()


def parse_month(value):
    try: return datetime.strptime(value, "%Y-%m").date()
    except (TypeError, ValueError): return date.today().replace(day=1)


def _is_htmx(request):
    return request.headers.get("HX-Request") == "true"


def _close_modal_response(request, response, target):
    response["HX-Trigger"] = json.dumps("closeModal")
    response["HX-Retarget"] = target
    return response


@login_required
def dashboard(request):
    employees = Employee.objects.all()
    leaves = LeaveRequest.objects.all()
    claims = Claim.objects.all()
    attendance = Attendance.objects.all()
    if not is_hr(request.user):
        dept_ids = managed_department_ids(request.user)
        employees = employees.filter(department_id__in=dept_ids)
        leaves = leaves.filter(employee__department_id__in=dept_ids)
        claims = claims.filter(employee__department_id__in=dept_ids)
        attendance = attendance.filter(employee__department_id__in=dept_ids)
    return render(request, "core/dashboard.html", {
        "total_employees": employees.filter(status__in=["active", "probation"]).count(),
        "total_departments": Department.objects.filter(id__in=managed_department_ids(request.user)).count() if not is_hr(request.user) else Department.objects.count(),
        "pending_leaves": leaves.filter(status="pending").count(),
        "pending_claims": claims.filter(status="pending").count(),
        "pending_bonuses": Bonus.objects.filter(status="pending").count() if is_hr(request.user) else 0,
        "today_attendance": attendance.filter(date=date.today()).count(),
        "recent_leaves": leaves.select_related("employee")[:6],
        "recent_claims": claims.select_related("employee", "claim_type")[:6],
        "department_counts": Department.objects.filter(id__in=managed_department_ids(request.user)).annotate(total=Count("employees")).order_by("-total")[:6] if not is_hr(request.user) else Department.objects.annotate(total=Count("employees")).order_by("-total")[:6],
    })

@login_required
def employee_list(request):
    employees = Employee.objects.select_related("department")
    if not is_hr(request.user):
        employees = employees.filter(department_id__in=managed_department_ids(request.user))
    return render(request, "core/employee_list.html", {"employees": employees})

@login_required
def employee_form(request, pk=None):
    if not is_hr(request.user): return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    employee = get_object_or_404(Employee, pk=pk) if pk else None
    form = EmployeeForm(request.POST or None, instance=employee)
    if request.method == "POST" and form.is_valid():
        form.save(); messages.success(request, "Rekod pekerja berjaya disimpan."); return redirect("employee_list")
    return render(request, "core/form.html", {"form": form, "title": "Edit Pekerja" if employee else "Tambah Pekerja"})

@login_required
def employee_delete(request, pk):
    if not is_hr(request.user): return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    employee = get_object_or_404(Employee, pk=pk)
    if request.method == "POST": employee.delete(); messages.success(request, "Pekerja telah dipadam.")
    return redirect("employee_list")

@login_required
def department_list(request):
    if not is_hr(request.user): return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    q = request.GET.get("q", "").strip()
    departments = Department.objects.annotate(total=Count("employees"))
    if q:
        departments = departments.filter(name__icontains=q)
    if request.headers.get("HX-Request") == "true":
        return render(request, "core/partials/department_table.html", {"departments": departments, "q": q})
    return render(request, "core/department_list.html", {"departments": departments, "q": q})

@login_required
def department_form(request, pk=None):
    if not is_hr(request.user): return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    department = get_object_or_404(Department, pk=pk) if pk else None
    form = DepartmentForm(request.POST or None, instance=department)
    if request.method == "POST" and form.is_valid():
        form.save(); messages.success(request, "Jabatan berjaya disimpan."); return redirect("department_list")
    return render(request, "core/form.html", {"form": form, "title": "Edit Jabatan" if department else "Tambah Jabatan"})

@login_required
def department_delete(request, pk):
    if not is_hr(request.user): return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    department = get_object_or_404(Department, pk=pk)
    if request.method == "POST": department.delete(); messages.success(request, "Jabatan telah dipadam.")
    return redirect("department_list")

@login_required
def leave_list(request):
    status = request.GET.get("status", "")
    leaves = LeaveRequest.objects.select_related("employee")
    if not is_hr(request.user):
        leaves = leaves.filter(employee__department_id__in=managed_department_ids(request.user))
    if status: leaves = leaves.filter(status=status)
    if request.headers.get("HX-Request") == "true":
        return render(request, "core/partials/leave_table.html", {"leaves": leaves, "status": status})
    return render(request, "core/leave_list.html", {"leaves": leaves, "status": status})


def _leave_table_response(request):
    """Pulangkan jadual cuti terkini untuk HTMX, dengan filter status semasa."""
    status = request.POST.get("status", "") or request.GET.get("status", "")
    leaves = LeaveRequest.objects.select_related("employee")
    if not is_hr(request.user):
        leaves = leaves.filter(employee__department_id__in=managed_department_ids(request.user))
    if status: leaves = leaves.filter(status=status)
    return render(request, "core/partials/leave_table.html", {"leaves": leaves, "status": status})

@login_required
def leave_form(request):
    if not is_hr(request.user): return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    status = request.POST.get("status", "") or request.GET.get("status", "")
    form = LeaveRequestForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save(); messages.success(request, "Permohonan cuti telah dihantar.")
        if _is_htmx(request):
            return _close_modal_response(request, _leave_table_response(request), "#leaveTableWrap")
        return redirect("leave_list")
    if _is_htmx(request):
        return render(request, "core/partials/leave_form.html", {"form": form, "title": "Mohon Cuti", "status": status})
    return render(request, "core/form.html", {"form": form, "title": "Mohon Cuti"})

@login_required
def leave_approve(request, pk):
    leave = get_object_or_404(LeaveRequest, pk=pk)
    if not can_review_employee(request.user, leave.employee): return HttpResponseForbidden("Tiada akses untuk pekerja ini.")
    if request.method == "POST":
        leave.status = "approved"; leave.approved_by = request.user; leave.approved_at = timezone.now(); leave.save()
        messages.success(request, "Cuti diluluskan.")
        if request.headers.get("HX-Request") == "true":
            return _leave_table_response(request)
    return redirect("leave_list")

@login_required
def leave_reject(request, pk):
    leave = get_object_or_404(LeaveRequest, pk=pk)
    if not can_review_employee(request.user, leave.employee): return HttpResponseForbidden("Tiada akses untuk pekerja ini.")
    if request.method == "POST":
        leave.status = "rejected"; leave.approved_by = request.user; leave.approved_at = timezone.now(); leave.save()
        messages.success(request, "Cuti ditolak.")
        if request.headers.get("HX-Request") == "true":
            return _leave_table_response(request)
    return redirect("leave_list")

@login_required
def attendance_list(request):
    if not is_hr(request.user): return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    return render(request, "core/attendance_list.html", {"records": Attendance.objects.select_related("employee").filter(date=date.today()), "form": AttendanceForm(), "today": date.today()})

@login_required
def attendance_check_in(request):
    if not is_hr(request.user): return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    if request.method == "POST":
        form = AttendanceForm(request.POST)
        if form.is_valid():
            employee = form.cleaned_data["employee"]
            record, created = Attendance.objects.get_or_create(employee=employee, date=date.today(), defaults={"check_in": timezone.localtime().time()})
            if not created and not record.check_in:
                record.check_in = timezone.localtime().time(); record.save()
            messages.success(request, f"Check-in direkod untuk {employee.full_name}.")
    return redirect("attendance_list")

@login_required
def attendance_check_out(request, pk):
    if not is_hr(request.user): return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    record = get_object_or_404(Attendance, pk=pk)
    if request.method == "POST":
        record.check_out = timezone.localtime().time(); record.save()
        messages.success(request, f"Check-out direkod untuk {record.employee.full_name}.")
    return redirect("attendance_list")

@login_required
def annual_leave_list(request):
    if not is_hr(request.user): return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    return render(request, "core/annual_leave_list.html", {"employees": Employee.objects.filter(status__in=["active", "probation"]).select_related("department")})

@login_required
def claim_list(request):
    status = request.GET.get("status", "")
    claims = Claim.objects.select_related("employee", "claim_type")
    if not is_hr(request.user):
        claims = claims.filter(employee__department_id__in=managed_department_ids(request.user))
    if status: claims = claims.filter(status=status)
    if request.headers.get("HX-Request") == "true":
        return render(request, "core/partials/claim_table.html", {"claims": claims, "status": status, "total": claims.aggregate(total=Sum("amount"))["total"] or 0})
    return render(request, "core/claim_list.html", {"claims": claims, "status": status, "total": claims.aggregate(total=Sum("amount"))["total"] or 0})


def _claim_table_response(request):
    status = request.POST.get("status", "") or request.GET.get("status", "")
    claims = Claim.objects.select_related("employee", "claim_type")
    if not is_hr(request.user):
        claims = claims.filter(employee__department_id__in=managed_department_ids(request.user))
    if status: claims = claims.filter(status=status)
    return render(request, "core/partials/claim_table.html", {"claims": claims, "status": status, "total": claims.aggregate(total=Sum("amount"))["total"] or 0})

@login_required
def claim_form(request):
    if not is_hr(request.user): return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    status = request.POST.get("status", "") or request.GET.get("status", "")
    form = ClaimForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        form.save(); messages.success(request, "Claim berjaya dihantar.")
        if _is_htmx(request):
            return _close_modal_response(request, _claim_table_response(request), "#claimTableWrap")
        return redirect("claim_list")
    if _is_htmx(request):
        return render(request, "core/partials/claim_form.html", {"form": form, "title": "Hantar Claim", "status": status})
    return render(request, "core/claim_form.html", {"form": form, "title": "Hantar Claim"})

@login_required
def claim_approve(request, pk):
    claim = get_object_or_404(Claim, pk=pk)
    if not can_review_employee(request.user, claim.employee): return HttpResponseForbidden("Tiada akses untuk pekerja ini.")
    if request.method == "POST":
        claim.status = "approved"; claim.reviewed_by = request.user; claim.reviewed_at = timezone.now(); claim.save()
        messages.success(request, "Claim diluluskan.")
        if request.headers.get("HX-Request") == "true":
            return _claim_table_response(request)
    return redirect("claim_list")

@login_required
def claim_reject(request, pk):
    claim = get_object_or_404(Claim, pk=pk)
    if not can_review_employee(request.user, claim.employee): return HttpResponseForbidden("Tiada akses untuk pekerja ini.")
    if request.method == "POST":
        claim.status = "rejected"; claim.reviewed_by = request.user; claim.reviewed_at = timezone.now(); claim.save()
        messages.success(request, "Claim ditolak.")
        if request.headers.get("HX-Request") == "true":
            return _claim_table_response(request)
    return redirect("claim_list")

@login_required
def claim_mark_paid(request, pk):
    if not is_hr(request.user): return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    claim = get_object_or_404(Claim, pk=pk)
    if request.method == "POST":
        claim.status = "paid"; claim.save(); messages.success(request, "Claim ditanda dibayar.")
        if request.headers.get("HX-Request") == "true":
            return _claim_table_response(request)
    return redirect("claim_list")

@login_required
def bonus_list(request):
    if not is_hr(request.user): return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    status, category = request.GET.get("status", ""), request.GET.get("category", "")
    bonuses = Bonus.objects.select_related("employee")
    if status: bonuses = bonuses.filter(status=status)
    if category: bonuses = bonuses.filter(category=category)
    if request.headers.get("HX-Request") == "true":
        return render(request, "core/partials/bonus_table.html", {"bonuses": bonuses, "status": status, "category": category, "total": bonuses.aggregate(total=Sum("amount"))["total"] or 0})
    return render(request, "core/bonus_list.html", {"bonuses": bonuses, "status": status, "category": category, "total": bonuses.aggregate(total=Sum("amount"))["total"] or 0})


def _bonus_table_response(request):
    status = request.POST.get("status", "") or request.GET.get("status", "")
    category = request.POST.get("category", "") or request.GET.get("category", "")
    bonuses = Bonus.objects.select_related("employee")
    if status: bonuses = bonuses.filter(status=status)
    if category: bonuses = bonuses.filter(category=category)
    return render(request, "core/partials/bonus_table.html", {"bonuses": bonuses, "status": status, "category": category, "total": bonuses.aggregate(total=Sum("amount"))["total"] or 0})

@login_required
def bonus_form(request):
    if not is_hr(request.user): return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    status = request.POST.get("status", "") or request.GET.get("status", "")
    category = request.POST.get("category", "") or request.GET.get("category", "")
    form = BonusForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save(); messages.success(request, "Rekod bonus/insentif dihantar.")
        if _is_htmx(request):
            return _close_modal_response(request, _bonus_table_response(request), "#bonusTableWrap")
        return redirect("bonus_list")
    if _is_htmx(request):
        return render(request, "core/partials/bonus_form.html", {"form": form, "title": "Tambah Bonus / Insentif", "status": status, "category": category})
    return render(request, "core/bonus_form.html", {"form": form, "title": "Tambah Bonus / Insentif"})

@login_required
def bonus_approve(request, pk):
    if not is_hr(request.user): return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    bonus = get_object_or_404(Bonus, pk=pk)
    if request.method == "POST":
        bonus.status = "approved"; bonus.reviewed_by = request.user; bonus.reviewed_at = timezone.now(); bonus.save()
        messages.success(request, "Bonus/insentif diluluskan.")
        if request.headers.get("HX-Request") == "true":
            return _bonus_table_response(request)
    return redirect("bonus_list")

@login_required
def bonus_reject(request, pk):
    if not is_hr(request.user): return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    bonus = get_object_or_404(Bonus, pk=pk)
    if request.method == "POST":
        bonus.status = "rejected"; bonus.reviewed_by = request.user; bonus.reviewed_at = timezone.now(); bonus.save()
        messages.success(request, "Bonus/insentif ditolak.")
        if request.headers.get("HX-Request") == "true":
            return _bonus_table_response(request)
    return redirect("bonus_list")

@login_required
def bonus_mark_paid(request, pk):
    if not is_hr(request.user): return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    bonus = get_object_or_404(Bonus, pk=pk)
    if request.method == "POST":
        bonus.status = "paid"; bonus.save(); messages.success(request, "Bonus/insentif ditanda dibayar.")
        if request.headers.get("HX-Request") == "true":
            return _bonus_table_response(request)
    return redirect("bonus_list")

@login_required
def payroll_list(request):
    if not is_hr(request.user): return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    month = parse_month(request.GET.get("month"))
    payrolls = Payroll.objects.select_related("employee").filter(month=month)
    totals = {"gross": sum(p.gross_pay for p in payrolls), "net": sum(p.net_pay for p in payrolls), "epf": sum(p.epf_employee + p.epf_employer for p in payrolls), "pcb": sum(p.pcb for p in payrolls), "claims": sum(p.claim_reimbursement for p in payrolls), "bonus": sum(p.bonus for p in payrolls)}
    return render(request, "core/payroll_list.html", {"payrolls": payrolls, "month": month, "totals": totals, "generate_form": PayrollGenerateForm(initial={"month": month.strftime("%Y-%m")})})

@login_required
def payroll_generate(request):
    if not is_hr(request.user): return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    if request.method == "POST":
        form = PayrollGenerateForm(request.POST)
        if form.is_valid():
            month = form.cleaned_data["month"]; created = 0
            for employee in Employee.objects.filter(status__in=["active", "probation"]):
                if Payroll.objects.filter(employee=employee, month=month).exists(): continue
                claims = Claim.objects.filter(employee=employee, status="approved", claim_date__year=month.year, claim_date__month=month.month)
                claim_total = claims.aggregate(total=Sum("amount"))["total"] or 0
                bonuses = Bonus.objects.filter(employee=employee, status="approved", period__year=month.year, period__month=month.month)
                bonus_total = bonuses.aggregate(total=Sum("amount"))["total"] or 0
                values = calculate_payroll(
                    employee, bonus=bonus_total, claim_reimbursement=claim_total,
                    auto_pcb=True, month=month.month, ytd=payroll_ytd(employee, month),
                )
                values["pcb_auto"] = values["pcb"]
                payroll = Payroll.objects.create(employee=employee, month=month, status="draft", **values)
                claims.update(payroll=payroll); bonuses.update(payroll=payroll)
                created += 1
            messages.success(request, f"{created} rekod payroll dijana untuk {month:%m/%Y}.")
        else: messages.error(request, "Bulan payroll tidak sah.")
    return redirect(f"/payroll/?month={request.POST.get('month', '')}")

@login_required
def payroll_edit(request, pk):
    if not is_hr(request.user): return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    payroll = get_object_or_404(Payroll, pk=pk)
    form = PayrollEditForm(request.POST or None, instance=payroll)
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False)
        values = calculate_payroll(
            obj.employee,
            allowance=obj.allowance,
            overtime=obj.overtime,
            bonus=obj.bonus,
            claim_reimbursement=obj.claim_reimbursement,
            unpaid_leave_deduction=obj.unpaid_leave_deduction,
            pcb=0,
            other_deduction=obj.other_deduction,
            basic=obj.basic_salary,
            auto_pcb=True, month=obj.month.month, ytd=payroll_ytd(obj.employee, obj.month, exclude_pk=obj.pk),
        )
        values["pcb_auto"] = values["pcb"]
        if obj.pcb_adjustment:
            values["pcb"] = values["pcb"] + obj.pcb_adjustment
            values["net_pay"] = values["net_pay"] - obj.pcb_adjustment
        for field, value in values.items(): setattr(obj, field, value)
        obj.save(); messages.success(request, "Payroll dikemas kini."); return redirect(f"/payroll/?month={obj.month:%Y-%m}")
    return render(request, "core/payroll_form.html", {"form": form, "payroll": payroll})

@login_required
def payroll_payslip(request, pk):
    payroll = get_object_or_404(Payroll.objects.select_related("employee"), pk=pk)
    if not is_hr(request.user):
        owns = EmployeeProfile.objects.filter(user=request.user, employee=payroll.employee).exists()
        if not owns:
            return HttpResponseForbidden("Anda hanya boleh melihat slip gaji sendiri.")
    return render(request, "core/payslip.html", {"payroll": payroll})

@login_required
def payroll_bank_export(request):
    if not is_hr(request.user): return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    month = parse_month(request.GET.get("month"))
    payrolls = Payroll.objects.select_related("employee").filter(month=month).order_by("employee__first_name")
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="bank_payment_{month:%Y_%m}.csv"'
    response.write("\ufeff")
    writer = csv.writer(response)
    writer.writerow(["No", "Nama Pekerja", "No Pekerja", "Bank", "Nama Akaun", "No Akaun", "Jumlah (RM)", "Rujukan"])
    for i, p in enumerate(payrolls, start=1):
        writer.writerow([i, p.employee.full_name, p.employee.emp_no, p.employee.bank_name, p.employee.bank_account_name, p.employee.bank_account_no, f"{p.net_pay:.2f}", f"SALARY {month:%m%Y}"])
    return response
