from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import render, redirect
from django.contrib.auth.models import User
from core.models import Department
from .models import DepartmentManager, AuditLog


def is_hr(user):
    return user.is_superuser or user.groups.filter(name="HR Admin").exists()


@login_required
def manager_assignments(request):
    if not is_hr(request.user):
        return HttpResponseForbidden("Akses hanya untuk HR Admin.")

    if request.method == "POST":
        if request.POST.get("remove_id"):
            DepartmentManager.objects.filter(pk=request.POST["remove_id"]).delete()
            messages.success(request, "Manager telah dikeluarkan daripada jabatan.")
            return redirect("governance:manager_assignments")

        department_id = request.POST.get("department")
        manager_id = request.POST.get("manager")
        if department_id and manager_id:
            department = Department.objects.get(pk=department_id)
            manager = User.objects.get(pk=manager_id)
            _, created = DepartmentManager.objects.get_or_create(department=department, manager=manager)
            if created:
                messages.success(request, f"{manager.username} dilantik sebagai co-manager {department.name}.")
            else:
                messages.info(request, f"{manager.username} sudah menjadi manager {department.name}.")
        return redirect("governance:manager_assignments")

    departments = Department.objects.prefetch_related("manager_assignments__manager").all()
    managers = User.objects.filter(groups__name="Manager").order_by("username")
    return render(request, "governance/manager_assignments.html", {"departments": departments, "managers": managers})


@login_required
def audit_list(request):
    if not is_hr(request.user):
        return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    logs = AuditLog.objects.select_related("user")
    action = request.GET.get("action", "")
    model = request.GET.get("model", "")
    q = request.GET.get("q", "")
    if action:
        logs = logs.filter(action=action)
    if model:
        logs = logs.filter(model_name__icontains=model)
    if q:
        logs = logs.filter(description__icontains=q)
    return render(request, "governance/audit_list.html", {"logs": logs[:500], "action": action, "model": model, "q": q})
