from django.contrib import admin
from .models import AppraisalCriterion, AppraisalCycle, Appraisal, AppraisalScore

admin.site.register(AppraisalCriterion)
admin.site.register(AppraisalCycle)

@admin.register(Appraisal)
class AppraisalAdmin(admin.ModelAdmin):
    list_display = ("employee", "cycle", "status", "overall_score", "rating")
    list_filter = ("cycle", "status")

admin.site.register(AppraisalScore)
