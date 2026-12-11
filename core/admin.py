from django.contrib import admin
from django.contrib.auth.admin import GroupAdmin as BaseGroupAdmin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import Group, User
from unfold.admin import ModelAdmin
from .models import Department, Employee, LeaveRequest, Attendance, Payroll, PayrollSettings, ClaimType, Claim, Bonus

admin.site.register(Department, ModelAdmin)
admin.site.register(Employee, ModelAdmin)
admin.site.register(LeaveRequest, ModelAdmin)
admin.site.register(Attendance, ModelAdmin)

@admin.register(Payroll)
class PayrollAdmin(ModelAdmin):
    list_display = ("employee", "month", "gross_pay", "pcb", "net_pay", "status")
    list_filter = ("month", "status")

@admin.register(PayrollSettings)
class PayrollSettingsAdmin(ModelAdmin):
    def has_add_permission(self, request): return not PayrollSettings.objects.exists()

admin.site.register(ClaimType, ModelAdmin)
admin.site.register(Claim, ModelAdmin)

@admin.register(Bonus)
class BonusAdmin(ModelAdmin):
    list_display = ("employee", "category", "bonus_type", "title", "period", "amount", "status")
    list_filter = ("category", "bonus_type", "status")

# Pengguna dan Kumpulan guna admin Django sedia ada, dicampur dengan
# ModelAdmin Unfold supaya rupa dan cirinya sama dengan model lain.
admin.site.unregister(User)
admin.site.unregister(Group)

@admin.register(User)
class UserAdmin(BaseUserAdmin, ModelAdmin):
    pass

@admin.register(Group)
class GroupAdmin(BaseGroupAdmin, ModelAdmin):
    pass
