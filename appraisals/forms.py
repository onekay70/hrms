from django import forms
from .models import AppraisalCycle, AppraisalCriterion


class CycleForm(forms.ModelForm):
    class Meta:
        model = AppraisalCycle
        fields = ["name", "start_date", "end_date", "self_review_deadline", "manager_review_deadline", "description"]
        widgets = {
            "start_date": forms.DateInput(attrs={"type": "date"}), "end_date": forms.DateInput(attrs={"type": "date"}),
            "self_review_deadline": forms.DateInput(attrs={"type": "date"}), "manager_review_deadline": forms.DateInput(attrs={"type": "date"}),
            "description": forms.Textarea(attrs={"rows": 2}),
        }
    def clean(self):
        cleaned = super().clean()
        s, e = cleaned.get("start_date"), cleaned.get("end_date")
        if s and e and e < s:
            self.add_error("end_date", "Tarikh tamat tidak boleh lebih awal daripada tarikh mula.")
        return cleaned


class CriterionForm(forms.ModelForm):
    class Meta:
        model = AppraisalCriterion
        fields = ["name", "description", "category", "weight", "order", "active"]
        widgets = {"description": forms.Textarea(attrs={"rows": 2})}
