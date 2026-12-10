from datetime import timedelta
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from ess.models import EmployeeProfile
from .models import OnboardingCase, OnboardingTask, OnboardingTemplate, OnboardingTaskTemplate
from .forms import OnboardingCaseForm, OnboardingTaskForm, OnboardingTemplateForm, OnboardingTaskTemplateForm


def is_hr(user):
    return user.is_superuser or user.groups.filter(name="HR Admin").exists()


@login_required
def onboarding_list(request):
    if not is_hr(request.user):
        return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    status = request.GET.get("status", "")
    cases = OnboardingCase.objects.select_related("employee", "template")
    if status:
        cases = cases.filter(status=status)
    return render(request, "onboarding/onboarding_list.html", {"cases": cases, "status": status})


@login_required
def onboarding_create(request):
    if not is_hr(request.user):
        return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    form = OnboardingCaseForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        case = form.save(commit=False)
        case.created_by = request.user
        case.save()
        if case.template:
            for item in case.template.tasks.all():
                OnboardingTask.objects.create(
                    case=case, title=item.title, description=item.description,
                    category=item.category, assigned_role=item.assigned_role,
                    due_date=case.start_date + timedelta(days=item.due_days),
                    order=item.order,
                )
        messages.success(request, "Onboarding pekerja berjaya dicipta.")
        return redirect("onboarding:onboarding_detail", pk=case.pk)
    return render(request, "onboarding/onboarding_form.html", {"form": form, "title": "Mula Onboarding"})


@login_required
def onboarding_detail(request, pk):
    if not is_hr(request.user):
        return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    case = get_object_or_404(OnboardingCase.objects.select_related("employee", "template"), pk=pk)
    task_form = OnboardingTaskForm(request.POST or None)
    if request.method == "POST" and "add_task" in request.POST and task_form.is_valid():
        task = task_form.save(commit=False)
        task.case = case
        task.save()
        messages.success(request, "Tugasan ditambah.")
        return redirect("onboarding:onboarding_detail", pk=case.pk)
    return render(request, "onboarding/onboarding_detail.html", {"case": case, "task_form": task_form})


@login_required
def task_toggle(request, pk):
    if not is_hr(request.user):
        return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    task = get_object_or_404(OnboardingTask, pk=pk)
    case = task.case
    if request.method == "POST":
        if task.status == "completed":
            task.status = "pending"
            task.completed_at = None
            task.completed_by = None
        else:
            task.status = "completed"
            task.completed_at = timezone.now()
            task.completed_by = request.user
        task.save()
        if case.total_tasks and case.completed_tasks == case.total_tasks:
            case.status = "completed"
            case.completed_at = timezone.now()
        else:
            case.status = "in_progress"
            case.completed_at = None
        case.save()
    return redirect("onboarding:onboarding_detail", pk=case.pk)


@login_required
def template_list(request):
    if not is_hr(request.user):
        return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    return render(request, "onboarding/template_list.html", {"templates": OnboardingTemplate.objects.all()})


@login_required
def template_form(request, pk=None):
    if not is_hr(request.user):
        return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    template = get_object_or_404(OnboardingTemplate, pk=pk) if pk else None
    form = OnboardingTemplateForm(request.POST or None, instance=template)
    if request.method == "POST" and form.is_valid():
        obj = form.save()
        messages.success(request, "Templat onboarding disimpan.")
        return redirect("onboarding:template_detail", pk=obj.pk)
    return render(request, "onboarding/template_form.html", {"form": form, "title": "Edit Templat" if template else "Tambah Templat"})


@login_required
def template_detail(request, pk):
    if not is_hr(request.user):
        return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    template = get_object_or_404(OnboardingTemplate, pk=pk)
    form = OnboardingTaskTemplateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        task = form.save(commit=False)
        task.template = template
        task.save()
        messages.success(request, "Tugasan templat ditambah.")
        return redirect("onboarding:template_detail", pk=template.pk)
    return render(request, "onboarding/template_detail.html", {"template": template, "form": form})


@login_required
def template_task_delete(request, pk):
    if not is_hr(request.user):
        return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    task = get_object_or_404(OnboardingTaskTemplate, pk=pk)
    template_id = task.template_id
    if request.method == "POST":
        task.delete()
        messages.success(request, "Tugasan templat dipadam.")
    return redirect("onboarding:template_detail", pk=template_id)


@login_required
def my_onboarding(request):
    profile = EmployeeProfile.objects.filter(user=request.user).first()
    if not profile:
        return render(request, "onboarding/not_linked.html")
    case = OnboardingCase.objects.filter(employee=profile.employee).order_by("-start_date").first()
    return render(request, "onboarding/my_onboarding.html", {"case": case, "employee": profile.employee})


@login_required
def my_task_complete(request, pk):
    profile = EmployeeProfile.objects.filter(user=request.user).first()
    if not profile:
        return HttpResponseForbidden("Akaun belum dipautkan.")
    task = get_object_or_404(OnboardingTask, pk=pk, case__employee=profile.employee)
    if task.assigned_role != "employee":
        return HttpResponseForbidden("Tugasan ini bukan untuk pekerja.")
    if request.method == "POST" and task.status != "completed":
        task.status = "completed"
        task.completed_at = timezone.now()
        task.completed_by = request.user
        task.save()
        case = task.case
        if case.total_tasks and case.completed_tasks == case.total_tasks:
            case.status = "completed"
            case.completed_at = timezone.now()
            case.save()
        messages.success(request, "Tugasan ditanda selesai.")
    return redirect("onboarding:my_onboarding")
