from django.contrib import admin
from unfold.admin import ModelAdmin
from .models import CompanyStatutory, EmployeeStatutory

admin.site.register(CompanyStatutory, ModelAdmin)

@admin.register(EmployeeStatutory)
class EmployeeStatutoryAdmin(ModelAdmin):
    list_display = ("employee", "ic_no", "epf_member_no", "tax_ref_no", "is_foreign")
