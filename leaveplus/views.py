from datetime import date
from decimal import Decimal, InvalidOperation

from django import forms
from django.apps import apps
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from hrcommon.utils import employee_for_user, is_hr
from . import services
from .models import CarryForward, LeavePolicy, LeaveRequestPlus


class RequestForm(forms.Form):
    policy = forms.ModelChoiceField(queryset=LeavePolicy.objects.none(), label="Jenis cuti")
    start_date = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}), label="Tarikh mula")
    end_date = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}), label="Tarikh tamat")
    reason = forms.CharField(widget=forms.Textarea(attrs={"rows": 2}), required=False, label="Sebab")
    attachment = forms.FileField(required=False, label="Dokumen sokongan")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["policy"].queryset = LeavePolicy.objects.filter(active=True)


def can_manage(user, employee):
    if is_hr(user):
        return True
    from governance.models import DepartmentManager
    return bool(employee.department_id) and DepartmentManager.objects.filter(manager=user, department_id=employee.department_id).exists()


@login_required
def my_requests(request):
    employee = employee_for_user(request.user)
    if not employee:
        return render(request, "leaveplus/my.html", {"linked": False})
    form = RequestForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        cd = form.cleaned_data
        days, errors = services.validate_request(employee, cd["policy"], cd["start_date"], cd["end_date"], bool(cd.get("attachment")))
        if errors:
            for e in errors:
                form.add_error(None, e)
        else:
            LeaveRequestPlus.objects.create(employee=employee, policy=cd["policy"], start_date=cd["start_date"], end_date=cd["end_date"],
                                            days=days, reason=cd["reason"], attachment=cd.get("attachment") or "")
            messages.success(request, f"Permohonan {days} hari dihantar untuk kelulusan.")
            return redirect("leaveplus:my")
    return render(request, "leaveplus/my.html", {
        "linked": True, "form": form, "requests": employee.leaveplus_requests.select_related("policy"),
        "carry": services.carry_available(employee, date.today()),
    })


@login_required
def cancel(request, pk):
    employee = employee_for_user(request.user)
    item = get_object_or_404(LeaveRequestPlus, pk=pk, employee=employee, status="pending") if employee else None
    if item and request.method == "POST":
        item.status = "cancelled"
        item.save()
        messages.success(request, "Permohonan dibatalkan.")
    return redirect("leaveplus:my")


@login_required
def attachment(request, pk):
    item = get_object_or_404(LeaveRequestPlus.objects.select_related("employee"), pk=pk)
    owner = employee_for_user(request.user)
    if not (owner and owner.pk == item.employee_id) and not can_manage(request.user, item.employee):
        return HttpResponseForbidden("Tiada akses.")
    if not item.attachment:
        raise Http404
    return FileResponse(item.attachment.open("rb"), as_attachment=True, filename=item.attachment.name.split("/")[-1])


@login_required
def approvals(request):
    qs = LeaveRequestPlus.objects.select_related("employee", "policy")
    if not is_hr(request.user):
        from governance.models import DepartmentManager
        dept_ids = DepartmentManager.objects.filter(manager=request.user).values_list("department_id", flat=True)
        qs = qs.filter(employee__department_id__in=list(dept_ids))
    status = request.GET.get("status", "pending")
    if status:
        qs = qs.filter(status=status)
    return render(request, "leaveplus/approvals.html", {"items": qs[:200], "status": status})


@login_required
def decide(request, pk):
    item = get_object_or_404(LeaveRequestPlus.objects.select_related("employee", "policy"), pk=pk)
    if not can_manage(request.user, item.employee):
        return HttpResponseForbidden("Anda tiada kuasa meluluskan permohonan ini.")
    if request.method == "POST" and item.status == "pending":
        decision = request.POST.get("decision")
        if decision == "approve":
            days, errors = services.validate_request(item.employee, item.policy, item.start_date, item.end_date, bool(item.attachment), exclude_pk=item.pk)
            if errors:
                messages.error(request, "Tidak boleh diluluskan: " + " ".join(errors))
                return redirect("leaveplus:approvals")
            item.status = "approved"
        elif decision == "reject":
            item.status = "rejected"
        else:
            return redirect("leaveplus:approvals")
        item.decided_by, item.decided_at = request.user, timezone.now()
        item.decision_note = request.POST.get("note", "")[:300]
        item.save()
        messages.success(request, "Keputusan direkodkan.")
    return redirect("leaveplus:approvals")


@login_required
def carry_forward(request):
    if not is_hr(request.user):
        return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    Employee = apps.get_model("core", "Employee")
    try:
        year = int(request.GET.get("year", date.today().year))
    except ValueError:
        year = date.today().year
    try:
        max_days = Decimal(request.GET.get("max", "5"))
    except InvalidOperation:
        max_days = Decimal("5")
    default_expiry = date(year + 1, 3, 31)
    existing = {c.employee_id: c for c in CarryForward.objects.filter(from_year=year)}
    if request.method == "POST":
        try:
            expires = date.fromisoformat(request.POST.get("expires_on", ""))
        except ValueError:
            expires = default_expiry
        created = 0
        for emp_id in request.POST.getlist("employee"):
            employee = Employee.objects.filter(pk=emp_id).first()
            if not employee or employee.pk in existing:
                continue
            try:
                days = Decimal(request.POST.get(f"days_{emp_id}", "0"))
            except InvalidOperation:
                continue
            if days > 0:
                CarryForward.objects.create(employee=employee, from_year=year, days=days, expires_on=expires, created_by=request.user)
                created += 1
        messages.success(request, f"{created} rekod bawa hadapan dicipta.")
        return redirect(f"/leave/carry-forward/?year={year}&max={max_days}")
    rows = []
    for e in Employee.objects.filter(status__in=["active", "probation"]):
        balance = Decimal(str(getattr(e, "annual_leave_balance", 0) or 0))
        rows.append({"employee": e, "balance": balance, "proposed": min(max(balance, Decimal("0")), max_days), "record": existing.get(e.pk)})
    return render(request, "leaveplus/carry_forward.html", {"rows": rows, "year": year, "max_days": max_days, "default_expiry": default_expiry})
