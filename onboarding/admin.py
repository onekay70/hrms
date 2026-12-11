from django.contrib import admin
from unfold.admin import ModelAdmin
from .models import OnboardingTemplate, OnboardingTaskTemplate, OnboardingCase, OnboardingTask

@admin.register(OnboardingTemplate)
class OnboardingTemplateAdmin(ModelAdmin):
    list_display = ("name", "job_title", "department", "active")

@admin.register(OnboardingTaskTemplate)
class OnboardingTaskTemplateAdmin(ModelAdmin):
    list_display = ("title", "template", "category", "assigned_role", "due_days")

@admin.register(OnboardingCase)
class OnboardingCaseAdmin(ModelAdmin):
    list_display = ("employee", "start_date", "status", "progress")

@admin.register(OnboardingTask)
class OnboardingTaskAdmin(ModelAdmin):
    list_display = ("title", "case", "category", "assigned_role", "due_date", "status")
    list_filter = ("status", "category", "assigned_role")
