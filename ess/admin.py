from django.contrib import admin
from unfold.admin import ModelAdmin
from .models import EmployeeProfile

@admin.register(EmployeeProfile)
class EmployeeProfileAdmin(ModelAdmin):
    list_display = ("user", "employee")
    search_fields = ("user__username", "employee__first_name", "employee__last_name")
