from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from core.models import Employee
from ess.models import EmployeeProfile
from governance.models import DepartmentManager
from .models import (AppraisalCycle, AppraisalCriterion, Appraisal, AppraisalScore,
                     RECOMMENDATION_CHOICES, rating_for)
from .forms import CycleForm, CriterionForm


def is_hr(user):
    return user.is_superuser or user.groups.filter(name="HR Admin").exists()


def deny(msg="Akses hanya untuk HR Admin."):
    return HttpResponseForbidden(msg)


def is_manager_of(user, employee):
    return bool(employee.department_id) and DepartmentManager.objects.filter(manager=user, department_id=employee.department_id).exists()


def is_owner(user, employee):
    return EmployeeProfile.objects.filter(user=user, employee=employee).exists()


def parse_score(value):
    try:
        score = int(value)
    except (TypeError, ValueError):
        return None
    return score if 1 <= score <= 5 else None


@login_required
def cycle_list(request):
    if not is_hr(request.user): return deny()
    form = CycleForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        cycle = form.save()
        messages.success(request, "Kitaran penilaian dicipta.")
        return redirect("appraisals:cycle_detail", pk=cycle.pk)
    return render(request, "appraisals/cycle_list.html", {"cycles": AppraisalCycle.objects.all(), "form": form})


@login_required
def cycle_detail(request, pk):
    if not is_hr(request.user): return deny()
    cycle = get_object_or_404(AppraisalCycle, pk=pk)
    appraisals = cycle.appraisals.select_related("employee", "employee__department")
    counts = {key: appraisals.filter(status=key).count() for key, _ in Appraisal._meta.get_field("status").choices}
    return render(request, "appraisals/cycle_detail.html", {"cycle": cycle, "appraisals": appraisals, "counts": counts})


@login_required
def cycle_open(request, pk):
    if not is_hr(request.user): return deny()
    cycle = get_object_or_404(AppraisalCycle, pk=pk)
    if request.method == "POST" and cycle.status == "draft":
        criteria = AppraisalCriterion.objects.filter(active=True)
        if not criteria.exists():
            messages.error(request, "Tiada kriteria aktif. Tambah kriteria dahulu.")
            return redirect("appraisals:cycle_detail", pk=cycle.pk)
        created = 0
        for emp in Employee.objects.filter(status__in=["active", "probation"], hire_date__lte=cycle.end_date):
            appraisal, was_created = Appraisal.objects.get_or_create(cycle=cycle, employee=emp)
            if was_created:
                for c in criteria:
                    AppraisalScore.objects.create(appraisal=appraisal, criterion_name=c.name, description=c.description,
                                                  category=c.category, weight=c.weight, order=c.order)
                created += 1
        cycle.status = "open"
        cycle.save()
        messages.success(request, f"Kitaran dibuka. {created} penilaian dijana.")
    return redirect("appraisals:cycle_detail", pk=cycle.pk)


@login_required
def cycle_close(request, pk):
    if not is_hr(request.user): return deny()
    cycle = get_object_or_404(AppraisalCycle, pk=pk)
    if request.method == "POST":
        cycle.status = "closed"
        cycle.save()
        messages.success(request, "Kitaran ditutup.")
    return redirect("appraisals:cycle_detail", pk=cycle.pk)


@login_required
def criteria_list(request):
    if not is_hr(request.user): return deny()
    form = CriterionForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Kriteria ditambah.")
        return redirect("appraisals:criteria_list")
    criteria = AppraisalCriterion.objects.all()
    total = sum(c.weight for c in criteria if c.active)
    return render(request, "appraisals/criteria_list.html", {"criteria": criteria, "form": form, "total_weight": total})


@login_required
def criterion_delete(request, pk):
    if not is_hr(request.user): return deny()
    item = get_object_or_404(AppraisalCriterion, pk=pk)
    if request.method == "POST":
        item.delete()
        messages.success(request, "Kriteria dipadam. Penilaian sedia ada tidak terjejas.")
    return redirect("appraisals:criteria_list")


def save_scores(request, appraisal, field_prefix, score_attr, comment_attr, require_all):
    scores = list(appraisal.scores.all())
    errors = False
    for s in scores:
        raw = request.POST.get(f"{field_prefix}_{s.pk}", "")
        value = parse_score(raw) if raw else None
        if raw and value is None:
            errors = True
        setattr(s, score_attr, value)
        setattr(s, comment_attr, request.POST.get(f"{field_prefix}_comment_{s.pk}", "").strip())
    if require_all and any(getattr(s, score_attr) is None for s in scores):
        errors = True
    if errors:
        return False
    for s in scores:
        s.save()
    return True


@login_required
def appraisal_open(request, pk):
    appraisal = get_object_or_404(Appraisal.objects.select_related("employee", "employee__department", "cycle"), pk=pk)
    user, employee = request.user, appraisal.employee
    role = "hr" if is_hr(user) else "self" if is_owner(user, employee) else "manager" if is_manager_of(user, employee) else None
    if not role:
        return deny("Anda tiada akses kepada penilaian ini.")
    if appraisal.cycle.status == "closed" and request.method == "POST":
        messages.error(request, "Kitaran ini telah ditutup.")
        return redirect("appraisals:appraisal_open", pk=pk)

    if request.method == "POST":
        action = request.POST.get("action", "save")
        if role == "self" and appraisal.status == "self_review":
            ok = save_scores(request, appraisal, "self", "self_score", "self_comment", action == "submit")
            if not ok:
                messages.error(request, "Skor mesti antara 1 hingga 5" + (" dan semua kriteria perlu dinilai." if action == "submit" else "."))
            else:
                appraisal.self_comment = request.POST.get("overall_comment", "").strip()
                if action == "submit":
                    appraisal.status, appraisal.self_submitted_at = "manager_review", timezone.now()
                appraisal.save()
                messages.success(request, "Penilaian kendiri dihantar." if action == "submit" else "Draf disimpan.")
        elif role in ("manager", "hr") and appraisal.status == "manager_review":
            ok = save_scores(request, appraisal, "mgr", "manager_score", "manager_comment", action == "submit")
            if not ok:
                messages.error(request, "Skor mesti antara 1 hingga 5" + (" dan semua kriteria perlu dinilai." if action == "submit" else "."))
            else:
                appraisal.manager_comment = request.POST.get("overall_comment", "").strip()
                appraisal.manager_reviewer = user
                if action == "submit":
                    appraisal.status, appraisal.manager_submitted_at = "hr_review", timezone.now()
                    appraisal.overall_score = appraisal.compute_score()
                    appraisal.rating = rating_for(appraisal.overall_score)
                appraisal.save()
                messages.success(request, "Penilaian dihantar kepada HR." if action == "submit" else "Draf disimpan.")
        elif role == "hr" and appraisal.status == "hr_review":
            if action == "return":
                appraisal.status = "manager_review"
                appraisal.hr_comment = request.POST.get("hr_comment", "").strip()
                appraisal.save()
                messages.success(request, "Dikembalikan kepada manager.")
            elif action == "finalize":
                appraisal.hr_comment = request.POST.get("hr_comment", "").strip()
                rec = request.POST.get("recommendation", "none")
                appraisal.recommendation = rec if rec in dict(RECOMMENDATION_CHOICES) else "none"
                appraisal.overall_score = appraisal.compute_score()
                appraisal.rating = rating_for(appraisal.overall_score)
                appraisal.status, appraisal.completed_at = "completed", timezone.now()
                appraisal.save()
                messages.success(request, "Penilaian dimuktamadkan.")
        elif role == "self" and appraisal.status == "completed" and action == "acknowledge":
            if not appraisal.acknowledged_at:
                appraisal.acknowledged_at = timezone.now()
                appraisal.save()
                messages.success(request, "Anda telah mengesahkan penerimaan keputusan penilaian.")
        return redirect("appraisals:appraisal_open", pk=pk)

    can_edit = (role == "self" and appraisal.status == "self_review") or (role in ("manager", "hr") and appraisal.status == "manager_review")
    show_self = True
    show_manager = role in ("hr", "manager") or appraisal.status == "completed"
    return render(request, "appraisals/appraisal_detail.html", {
        "appraisal": appraisal, "scores": appraisal.scores.all(), "role": role, "can_edit": can_edit,
        "show_manager": show_manager, "recommendations": RECOMMENDATION_CHOICES, "scale": [1, 2, 3, 4, 5],
    })


@login_required
def my_appraisals(request):
    profile = EmployeeProfile.objects.filter(user=request.user).first()
    if not profile:
        return render(request, "appraisals/not_linked.html")
    items = Appraisal.objects.filter(employee=profile.employee, cycle__status__in=["open", "closed"]).select_related("cycle")
    return render(request, "appraisals/my_appraisals.html", {"appraisals": items})


@login_required
def team_appraisals(request):
    dept_ids = DepartmentManager.objects.filter(manager=request.user).values_list("department_id", flat=True)
    items = Appraisal.objects.filter(employee__department_id__in=dept_ids, cycle__status="open").select_related("cycle", "employee")
    return render(request, "appraisals/team_appraisals.html", {"appraisals": items})
