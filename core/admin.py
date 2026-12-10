from django.contrib import admin
from .models import Department, Employee, LeaveRequest, Attendance, Payroll, PayrollSettings, ClaimType, Claim, Bonus

admin.site.register(Department)
admin.site.register(Employee)
admin.site.register(LeaveRequest)
admin.site.register(Attendance)

@admin.register(Payroll)
class PayrollAdmin(admin.ModelAdmin):
    list_display = ("employee", "month", "gross_pay", "pcb", "net_pay", "status")
    list_filter = ("month", "status")

@admin.register(PayrollSettings)
class PayrollSettingsAdmin(admin.ModelAdmin):
    def has_add_permission(self, request): return not PayrollSettings.objects.exists()

admin.site.register(ClaimType)
admin.site.register(Claim)

@admin.register(Bonus)
class BonusAdmin(admin.ModelAdmin):
    list_display = ("employee", "category", "bonus_type", "title", "period", "amount", "status")
    list_filter = ("category", "bonus_type", "status")
