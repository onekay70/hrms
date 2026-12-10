from django import forms
from .models import OnboardingCase, OnboardingTask, OnboardingTemplate, OnboardingTaskTemplate


class OnboardingCaseForm(forms.ModelForm):
    class Meta:
        model = OnboardingCase
        fields = ["employee", "template", "start_date", "target_completion_date", "notes"]
        widgets = {"start_date": forms.DateInput(attrs={"type": "date"}), "target_completion_date": forms.DateInput(attrs={"type": "date"}), "notes": forms.Textarea(attrs={"rows": 3})}


class OnboardingTaskForm(forms.ModelForm):
    class Meta:
        model = OnboardingTask
        fields = ["title", "description", "category", "assigned_role", "due_date", "notes"]
        widgets = {"due_date": forms.DateInput(attrs={"type": "date"}), "description": forms.Textarea(attrs={"rows": 2}), "notes": forms.Textarea(attrs={"rows": 2})}


class OnboardingTemplateForm(forms.ModelForm):
    class Meta:
        model = OnboardingTemplate
        fields = ["name", "job_title", "department", "description", "active"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}


class OnboardingTaskTemplateForm(forms.ModelForm):
    class Meta:
        model = OnboardingTaskTemplate
        fields = ["title", "description", "category", "assigned_role", "due_days", "order"]
        widgets = {"description": forms.Textarea(attrs={"rows": 2})}
