from django.contrib import admin
from django.contrib.auth.admin import GroupAdmin as BaseGroupAdmin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import Group, User
from unfold.admin import ModelAdmin
from .models import Department, Employee, LeaveRequest, Attendance, Payroll, PayrollSettings, ClaimType, Claim, Bonus, LoginFailure, PasswordResetConfirmAttempt, PasswordResetRequest, UserPreference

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


@admin.register(UserPreference)
class UserPreferenceAdmin(ModelAdmin):
    list_display = ("user", "theme")
    list_filter = ("theme",)
    search_fields = ("user__username", "user__email")


@admin.register(LoginFailure)
class LoginFailureAdmin(ModelAdmin):
    """Rekod cubaan gagal. Hanya untuk dibaca, bukan untuk diedit."""
    list_display = ("username", "ip", "created_at")
    list_filter = ("created_at",)
    search_fields = ("username", "ip")
    date_hierarchy = "created_at"

    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False


@admin.register(PasswordResetRequest)
class PasswordResetRequestAdmin(ModelAdmin):
    """Rekod permintaan set semula. Hanya untuk dibaca."""
    list_display = ("ip", "created_at")
    list_filter = ("created_at",)
    search_fields = ("ip",)
    date_hierarchy = "created_at"

    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False


@admin.register(PasswordResetConfirmAttempt)
class PasswordResetConfirmAttemptAdmin(ModelAdmin):
    """Rekod cubaan tetapkan kata laluan baharu. Hanya untuk dibaca."""
    list_display = ("ip", "created_at")
    list_filter = ("created_at",)
    search_fields = ("ip",)
    date_hierarchy = "created_at"

    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
