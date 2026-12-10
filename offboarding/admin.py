from django.contrib import admin
from .models import OffboardingTaskTemplate, OffboardingCase, OffboardingTask

admin.site.register(OffboardingTaskTemplate)

@admin.register(OffboardingCase)
class OffboardingCaseAdmin(admin.ModelAdmin):
    list_display = ("employee", "reason", "last_working_day", "status")
    list_filter = ("status", "reason")

@admin.register(OffboardingTask)
class OffboardingTaskAdmin(admin.ModelAdmin):
    list_display = ("title", "case", "assigned_role", "due_date", "status")
    list_filter = ("status", "assigned_role")
