from django import forms
from core.models import Employee
from .models import OffboardingCase, OffboardingTask, OffboardingTaskTemplate


class OffboardingCaseForm(forms.ModelForm):
    class Meta:
        model = OffboardingCase
        fields = ["employee", "reason", "notice_date", "last_working_day", "notes"]
        widgets = {"notice_date": forms.DateInput(attrs={"type": "date"}), "last_working_day": forms.DateInput(attrs={"type": "date"}), "notes": forms.Textarea(attrs={"rows": 3})}
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["employee"].queryset = Employee.objects.filter(status__in=["active", "probation"])
    def clean(self):
        cleaned = super().clean()
        notice, last = cleaned.get("notice_date"), cleaned.get("last_working_day")
        if notice and last and last < notice:
            self.add_error("last_working_day", "Hari terakhir tidak boleh lebih awal daripada tarikh notis.")
        return cleaned


class ExitInterviewForm(forms.ModelForm):
    class Meta:
        model = OffboardingCase
        fields = ["exit_interview_notes", "rehire_eligible"]
        widgets = {"exit_interview_notes": forms.Textarea(attrs={"rows": 5})}


class OffboardingTaskForm(forms.ModelForm):
    class Meta:
        model = OffboardingTask
        fields = ["title", "description", "category", "assigned_role", "due_date"]
        widgets = {"due_date": forms.DateInput(attrs={"type": "date"}), "description": forms.Textarea(attrs={"rows": 2})}


class OffboardingTaskTemplateForm(forms.ModelForm):
    class Meta:
        model = OffboardingTaskTemplate
        fields = ["title", "description", "category", "assigned_role", "due_days_before_last_day", "order", "active"]
        widgets = {"description": forms.Textarea(attrs={"rows": 2})}
