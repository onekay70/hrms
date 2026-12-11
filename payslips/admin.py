from django.contrib import admin
from unfold.admin import ModelAdmin
from .models import PayslipEmailLog

@admin.register(PayslipEmailLog)
class PayslipEmailLogAdmin(ModelAdmin):
    list_display = ("payroll", "to_email", "success", "sent_by", "sent_at")
    list_filter = ("success",)
