from django.contrib.auth.models import Group
from . import registry
from .models import Role, UserRole


class AccessContext:
    def __init__(self, user, level, perms):
        self.user, self.level, self.perms = user, level, perms
        self.is_superuser = bool(user.is_superuser)

    def allows(self, module, write=False):
        if self.is_superuser:
            return True
        meta = registry.MODULE_MAP.get(module)
        if not meta or registry.LEVELS[self.level] < registry.LEVELS[meta["min_level"]]:
            return False
        access = self.perms.get(module)
        return access == "manage" if write else access in ("view", "manage")

    def __getitem__(self, key):
        if key == "level":
            return "hr" if self.is_superuser else self.level
        if key == "is_superuser":
            return self.is_superuser
        module, _, access = key.rpartition("_")
        if access not in ("view", "manage"):
            return False
        return self.allows(module, write=(access == "manage"))


def legacy_role_name(user):
    names = set(user.groups.values_list("name", flat=True))
    if "HR Admin" in names: return "HR Admin"
    if "Manager" in names: return "Manager"
    return "Employee"


def build_context(user):
    if user.is_superuser:
        return AccessContext(user, "hr", {})
    assignment = UserRole.objects.select_related("role").filter(user=user, role__is_active=True).first()
    name = assignment.role.name if assignment else legacy_role_name(user)
    role = assignment.role if assignment else Role.objects.filter(name=name).first()
    if name == "HR Admin":
        # HR Admin sentiasa mendapat semua modul, termasuk modul yang ditambah selepas pemasangan awal.
        return AccessContext(user, "hr", {m["code"]: "manage" for m in registry.MODULES})
    if role:
        perms = dict(role.permissions.values_list("module", "access"))
        return AccessContext(user, role.base_level, perms)
    default = next(r for r in registry.DEFAULT_ROLES if r["name"] == name)
    return AccessContext(user, default["level"], dict(default["perms"]))


def sync_groups(user, role):
    target = registry.BASE_GROUPS[role.base_level]
    for name in registry.BASE_GROUPS.values():
        group, _ = Group.objects.get_or_create(name=name)
        if name == target:
            user.groups.add(group)
        else:
            user.groups.remove(group)


def log_change(request, description):
    try:
        from governance.models import AuditLog
        AuditLog.objects.create(user=request.user, action="update", model_name="RBAC", description=description,
                                ip_address=request.META.get("REMOTE_ADDR"))
    except Exception:
        pass
