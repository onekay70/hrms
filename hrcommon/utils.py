from decimal import Decimal, InvalidOperation

from django.contrib.auth import get_user_model
from django.db.models import Q


def dec(obj, name, default="0"):
    value = getattr(obj, name, None)
    if callable(value):
        value = value()
    try:
        return Decimal(str(default if value is None else value))
    except (InvalidOperation, ValueError):
        try:
            return Decimal(str(default))
        except (InvalidOperation, ValueError):
            return Decimal("0")


def is_hr(user):
    return bool(user.is_authenticated and (user.is_superuser or user.groups.filter(name="HR Admin").exists()))


def employee_for_user(user):
    from ess.models import EmployeeProfile
    profile = EmployeeProfile.objects.filter(user=user).select_related("employee").first()
    return profile.employee if profile else None


def user_for_employee(employee):
    from ess.models import EmployeeProfile
    profile = EmployeeProfile.objects.filter(employee=employee).select_related("user").first()
    return profile.user if profile else None


def employee_email(employee):
    email = getattr(employee, "email", "") or ""
    if email:
        return email
    user = user_for_employee(employee)
    return (user.email if user else "") or ""


def hr_users():
    User = get_user_model()
    return User.objects.filter(is_active=True).filter(Q(is_superuser=True) | Q(groups__name="HR Admin")).distinct()


def manager_users(employee):
    from governance.models import DepartmentManager
    if not getattr(employee, "department_id", None):
        return []
    rows = DepartmentManager.objects.filter(department_id=employee.department_id).select_related("manager")
    return [r.manager for r in rows if r.manager.is_active]


def digits(value):
    return "".join(ch for ch in str(value or "") if ch.isdigit())
