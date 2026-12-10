from django.contrib import admin
from .models import CompanyStatutory, EmployeeStatutory

admin.site.register(CompanyStatutory)

@admin.register(EmployeeStatutory)
class EmployeeStatutoryAdmin(admin.ModelAdmin):
    list_display = ("employee", "ic_no", "epf_member_no", "tax_ref_no", "is_foreign")
