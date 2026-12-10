from django.contrib import messages
from django.shortcuts import redirect
from rbac import registry, services

HR = "HR Admin"
MANAGER = "Manager"
EMPLOYEE = "Employee"


def get_role(user):
    if user.is_superuser:
        return HR
    return services.legacy_role_name(user)


class RoleAccessMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = request.user
        if not user.is_authenticated:
            return self.get_response(request)
        ctx = services.build_context(user)
        request.rbac = ctx
        request.role = get_role(user)
        if user.is_superuser:
            return self.get_response(request)
        # Admin Django guna kebenaran sendiri (is_staff). RBAC hanya halang staf bukan admin.
        if request.path_info.startswith("/admin/"):
            if user.is_staff:
                return self.get_response(request)
            return redirect("/ess/")

        kind, module = registry.match(request.path_info)
        if kind in ("self", "exempt"):
            return self.get_response(request)
        if kind == "unmapped":
            if registry.LEVELS[ctx.level] >= registry.LEVELS["manager"]:
                return self.get_response(request)
            return redirect("/ess/")

        write = request.method not in ("GET", "HEAD", "OPTIONS")
        if ctx.allows(module, write=write):
            return self.get_response(request)
        if write and ctx.allows(module, write=False):
            messages.error(request, "Peranan anda hanya boleh melihat modul ini, bukan mengubah.")
            return redirect(request.META.get("HTTP_REFERER") or "/ess/")
        return redirect("/ess/")
