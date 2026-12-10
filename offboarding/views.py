from datetime import timedelta
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from ess.models import EmployeeProfile
from .models import OffboardingCase, OffboardingTask, OffboardingTaskTemplate
from .forms import OffboardingCaseForm, ExitInterviewForm, OffboardingTaskForm, OffboardingTaskTemplateForm


def is_hr(user):
    return user.is_superuser or user.groups.filter(name="HR Admin").exists()


def deny():
    return HttpResponseForbidden("Akses hanya untuk HR Admin.")


def refresh_case_status(case):
    if case.status == "cancelled":
        return
    if case.total_tasks and case.completed_tasks == case.total_tasks:
        case.status = "completed"
        case.completed_at = timezone.now()
        employee = case.employee
        if employee.status != "resigned":
            employee.status = "resigned"
            employee.save()
    else:
        case.status = "in_progress"
        case.completed_at = None
    case.save()


@login_required
def offboarding_list(request):
    if not is_hr(request.user): return deny()
    status = request.GET.get("status", "")
    cases = OffboardingCase.objects.select_related("employee")
    if status: cases = cases.filter(status=status)
    return render(request, "offboarding/offboarding_list.html", {"cases": cases, "status": status})


@login_required
def offboarding_create(request):
    if not is_hr(request.user): return deny()
    form = OffboardingCaseForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        case = form.save(commit=False)
        case.created_by = request.user
        case.save()
        for item in OffboardingTaskTemplate.objects.filter(active=True):
            OffboardingTask.objects.create(
                case=case, title=item.title, description=item.description, category=item.category,
                assigned_role=item.assigned_role, order=item.order,
                due_date=case.last_working_day - timedelta(days=item.due_days_before_last_day),
            )
        messages.success(request, "Offboarding berjaya dimulakan.")
        return redirect("offboarding:offboarding_detail", pk=case.pk)
    return render(request, "offboarding/offboarding_form.html", {"form": form, "title": "Mula Offboarding"})


@login_required
def offboarding_detail(request, pk):
    if not is_hr(request.user): return deny()
    case = get_object_or_404(OffboardingCase.objects.select_related("employee"), pk=pk)
    task_form = OffboardingTaskForm()
    interview_form = ExitInterviewForm(instance=case)
    if request.method == "POST":
        if "add_task" in request.POST:
            task_form = OffboardingTaskForm(request.POST)
            if task_form.is_valid():
                task = task_form.save(commit=False)
                task.case = case
                task.save()
                refresh_case_status(case)
                messages.success(request, "Tugasan ditambah.")
                return redirect("offboarding:offboarding_detail", pk=case.pk)
        elif "save_interview" in request.POST:
            interview_form = ExitInterviewForm(request.POST, instance=case)
            if interview_form.is_valid():
                interview_form.save()
                messages.success(request, "Nota exit interview disimpan.")
                return redirect("offboarding:offboarding_detail", pk=case.pk)
    return render(request, "offboarding/offboarding_detail.html", {"case": case, "task_form": task_form, "interview_form": interview_form})


@login_required
def offboarding_cancel(request, pk):
    if not is_hr(request.user): return deny()
    case = get_object_or_404(OffboardingCase, pk=pk)
    if request.method == "POST":
        case.status = "cancelled"
        case.save()
        messages.success(request, "Offboarding dibatalkan.")
    return redirect("offboarding:offboarding_detail", pk=case.pk)


@login_required
def task_toggle(request, pk):
    if not is_hr(request.user): return deny()
    task = get_object_or_404(OffboardingTask, pk=pk)
    case = task.case
    if request.method == "POST":
        if task.status == "completed":
            task.status, task.completed_at, task.completed_by = "pending", None, None
        else:
            task.status, task.completed_at, task.completed_by = "completed", timezone.now(), request.user
        task.save()
        refresh_case_status(case)
    return redirect("offboarding:offboarding_detail", pk=case.pk)


@login_required
def template_list(request):
    if not is_hr(request.user): return deny()
    form = OffboardingTaskTemplateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Tugasan templat ditambah.")
        return redirect("offboarding:template_list")
    return render(request, "offboarding/template_list.html", {"templates": OffboardingTaskTemplate.objects.all(), "form": form})


@login_required
def template_delete(request, pk):
    if not is_hr(request.user): return deny()
    item = get_object_or_404(OffboardingTaskTemplate, pk=pk)
    if request.method == "POST":
        item.delete()
        messages.success(request, "Tugasan templat dipadam.")
    return redirect("offboarding:template_list")


@login_required
def my_offboarding(request):
    profile = EmployeeProfile.objects.filter(user=request.user).first()
    if not profile:
        return render(request, "offboarding/not_linked.html")
    case = OffboardingCase.objects.filter(employee=profile.employee).exclude(status="cancelled").order_by("-last_working_day").first()
    return render(request, "offboarding/my_offboarding.html", {"case": case})


@login_required
def my_task_complete(request, pk):
    profile = EmployeeProfile.objects.filter(user=request.user).first()
    if not profile:
        return HttpResponseForbidden("Akaun belum dipautkan.")
    task = get_object_or_404(OffboardingTask, pk=pk, case__employee=profile.employee)
    if task.assigned_role != "employee":
        return HttpResponseForbidden("Tugasan ini bukan untuk pekerja.")
    if request.method == "POST" and task.status != "completed":
        task.status, task.completed_at, task.completed_by = "completed", timezone.now(), request.user
        task.save()
        refresh_case_status(task.case)
        messages.success(request, "Tugasan ditanda selesai.")
    return redirect("offboarding:my_offboarding")
