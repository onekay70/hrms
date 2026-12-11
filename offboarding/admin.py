from django.contrib import admin
from unfold.admin import ModelAdmin
from .models import OffboardingTaskTemplate, OffboardingCase, OffboardingTask

admin.site.register(OffboardingTaskTemplate, ModelAdmin)

@admin.register(OffboardingCase)
class OffboardingCaseAdmin(ModelAdmin):
    list_display = ("employee", "reason", "last_working_day", "status")
    list_filter = ("status", "reason")

@admin.register(OffboardingTask)
class OffboardingTaskAdmin(ModelAdmin):
    list_display = ("title", "case", "assigned_role", "due_date", "status")
    list_filter = ("status", "assigned_role")
