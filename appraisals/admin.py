from django.contrib import admin
from unfold.admin import ModelAdmin
from .models import AppraisalCriterion, AppraisalCycle, Appraisal, AppraisalScore

admin.site.register(AppraisalCriterion, ModelAdmin)
admin.site.register(AppraisalCycle, ModelAdmin)

@admin.register(Appraisal)
class AppraisalAdmin(ModelAdmin):
    list_display = ("employee", "cycle", "status", "overall_score", "rating")
    list_filter = ("cycle", "status")

admin.site.register(AppraisalScore, ModelAdmin)
