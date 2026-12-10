from django.contrib import admin
from .models import OnboardingTemplate, OnboardingTaskTemplate, OnboardingCase, OnboardingTask

@admin.register(OnboardingTemplate)
class OnboardingTemplateAdmin(admin.ModelAdmin):
    list_display = ("name", "job_title", "department", "active")

@admin.register(OnboardingTaskTemplate)
class OnboardingTaskTemplateAdmin(admin.ModelAdmin):
    list_display = ("title", "template", "category", "assigned_role", "due_days")

@admin.register(OnboardingCase)
class OnboardingCaseAdmin(admin.ModelAdmin):
    list_display = ("employee", "start_date", "status", "progress")

@admin.register(OnboardingTask)
class OnboardingTaskAdmin(admin.ModelAdmin):
    list_display = ("title", "case", "category", "assigned_role", "due_date", "status")
    list_filter = ("status", "category", "assigned_role")
