from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.http import HttpResponseForbidden
from django.shortcuts import render, redirect, get_object_or_404
from . import registry, services
from .models import Role, RolePermission, UserRole, LEVEL_CHOICES

User = get_user_model()


def superuser_only(view):
    @login_required
    def wrapper(request, *args, **kwargs):
        if not request.user.is_superuser:
            return HttpResponseForbidden("Hanya superuser boleh mengurus peranan dan hak akses.")
        return view(request, *args, **kwargs)
    wrapper.__name__ = view.__name__
    return wrapper


@superuser_only
def role_list(request):
    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        level = request.POST.get("base_level", "employee")
        if not name or level not in registry.LEVELS or Role.objects.filter(name__iexact=name).exists():
            messages.error(request, "Nama peranan kosong atau sudah wujud.")
        else:
            role = Role.objects.create(name=name, description=request.POST.get("description", "").strip(), base_level=level)
            services.log_change(request, f"Peranan '{name}' dicipta ({level})")
            return redirect("rbac:role_edit", pk=role.pk)
    roles = Role.objects.annotate(members=Count("assignments"), perm_count=Count("permissions", distinct=True))
    return render(request, "rbac/role_list.html", {"roles": roles, "levels": LEVEL_CHOICES})


@superuser_only
def role_edit(request, pk):
    role = get_object_or_404(Role, pk=pk)
    locked = role.name == "HR Admin"
    if request.method == "POST" and not locked:
        if not role.is_system:
            role.description = request.POST.get("description", role.description).strip()
            level = request.POST.get("base_level", role.base_level)
            if level in registry.LEVELS:
                role.base_level = level
            role.is_active = "is_active" in request.POST
        role.save()
        role.permissions.all().delete()
        for m in registry.MODULES:
            choice = request.POST.get(f"mod_{m['code']}", "none")
            allowed = registry.LEVELS[role.base_level] >= registry.LEVELS[m["min_level"]]
            if choice in ("view", "manage") and allowed:
                RolePermission.objects.create(role=role, module=m["code"], access=choice)
        for assignment in role.assignments.select_related("user"):
            services.sync_groups(assignment.user, role)
        services.log_change(request, f"Kebenaran peranan '{role.name}' dikemas kini")
        messages.success(request, "Peranan disimpan.")
        return redirect("rbac:role_edit", pk=role.pk)
    current = dict(role.permissions.values_list("module", "access"))
    rows = []
    for m in registry.MODULES:
        rows.append({**m, "allowed": registry.LEVELS[role.base_level] >= registry.LEVELS[m["min_level"]],
                     "min_label": registry.LEVEL_LABELS[m["min_level"]],
                     "value": "manage" if locked else current.get(m["code"], "none")})
    return render(request, "rbac/role_edit.html", {"role": role, "rows": rows, "locked": locked, "levels": LEVEL_CHOICES})


@superuser_only
def role_delete(request, pk):
    role = get_object_or_404(Role, pk=pk)
    if request.method == "POST":
        if role.is_system:
            messages.error(request, "Peranan sistem tidak boleh dipadam.")
        elif role.assignments.exists():
            messages.error(request, "Peranan masih digunakan. Tukar peranan pengguna dahulu.")
        else:
            name = role.name
            role.delete()
            services.log_change(request, f"Peranan '{name}' dipadam")
            messages.success(request, "Peranan dipadam.")
    return redirect("rbac:role_list")


@superuser_only
def user_assign(request):
    if request.method == "POST":
        user = get_object_or_404(User, pk=request.POST.get("user_id"), is_superuser=False)
        role_id = request.POST.get("role")
        if role_id == "":
            UserRole.objects.filter(user=user).delete()
            services.log_change(request, f"Peranan RBAC pengguna {user.username} dibuang (guna kumpulan lama)")
        else:
            role = get_object_or_404(Role, pk=role_id, is_active=True)
            UserRole.objects.update_or_create(user=user, defaults={"role": role})
            services.sync_groups(user, role)
            services.log_change(request, f"Pengguna {user.username} diberi peranan '{role.name}'")
        messages.success(request, f"Peranan untuk {user.username} dikemas kini.")
        return redirect("rbac:user_assign")
    assigned = {a.user_id: a.role for a in UserRole.objects.select_related("role")}
    users = []
    for u in User.objects.filter(is_active=True, is_superuser=False).order_by("username"):
        users.append({"user": u, "role": assigned.get(u.pk), "legacy": services.legacy_role_name(u)})
    return render(request, "rbac/user_assign.html", {"users": users, "roles": Role.objects.filter(is_active=True)})
