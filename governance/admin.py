from django.contrib import admin
from unfold.admin import ModelAdmin
from .models import DepartmentManager, AuditLog

@admin.register(DepartmentManager)
class DepartmentManagerAdmin(ModelAdmin):
    list_display = ("department", "manager")
    list_filter = ("department",)

@admin.register(AuditLog)
class AuditLogAdmin(ModelAdmin):
    list_display = ("created_at", "user", "action", "model_name", "description")
    list_filter = ("action", "model_name")
    readonly_fields = ("user", "action", "model_name", "object_id", "description", "old_values", "new_values", "ip_address", "created_at")

    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
