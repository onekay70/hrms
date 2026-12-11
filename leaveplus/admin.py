from django.contrib import admin
from unfold.admin import ModelAdmin
from .models import LeavePolicy, LeaveRequestPlus, CarryForward

admin.site.register(LeavePolicy, ModelAdmin)
admin.site.register(CarryForward, ModelAdmin)

@admin.register(LeaveRequestPlus)
class LeaveRequestPlusAdmin(ModelAdmin):
    list_display = ("employee", "policy", "start_date", "end_date", "days", "status")
    list_filter = ("status", "policy")
