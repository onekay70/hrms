def roles(request):
    user = getattr(request, "user", None)
    is_authenticated = bool(user and user.is_authenticated)
    is_hr = is_authenticated and (user.is_superuser or user.groups.filter(name="HR Admin").exists())
    is_manager = is_authenticated and user.groups.filter(name="Manager").exists()
    is_employee = is_authenticated and not is_hr and not is_manager
    return {
        "is_hr_admin": is_hr,
        "is_manager": is_manager,
        "is_employee_role": is_employee,
    }
