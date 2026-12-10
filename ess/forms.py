from django import forms
from django.db.models import Sum
from core.models import LeaveRequest, Claim


class EssLeaveForm(forms.ModelForm):
    class Meta:
        model = LeaveRequest
        fields = ["leave_type", "start_date", "end_date", "reason"]
        widgets = {
            "start_date": forms.DateInput(attrs={"type": "date"}),
            "end_date": forms.DateInput(attrs={"type": "date"}),
            "reason": forms.Textarea(attrs={"rows": 3}),
        }

    def clean(self):
        cleaned = super().clean()
        start, end = cleaned.get("start_date"), cleaned.get("end_date")
        if start and end and end < start:
            raise forms.ValidationError("Tarikh tamat tidak boleh lebih awal daripada tarikh mula.")
        return cleaned


class EssClaimForm(forms.ModelForm):
    class Meta:
        model = Claim
        fields = ["claim_type", "claim_date", "amount", "description", "receipt"]
        widgets = {
            "claim_date": forms.DateInput(attrs={"type": "date"}),
            "description": forms.Textarea(attrs={"rows": 3}),
            "amount": forms.NumberInput(attrs={"step": "0.01"}),
        }

    def __init__(self, *args, employee=None, **kwargs):
        self.employee = employee
        super().__init__(*args, **kwargs)
        self.fields["claim_type"].queryset = self.fields["claim_type"].queryset.filter(active=True)

    def clean(self):
        cleaned = super().clean()
        claim_type = cleaned.get("claim_type")
        receipt = cleaned.get("receipt")
        amount = cleaned.get("amount")
        claim_date = cleaned.get("claim_date")
        if claim_type and claim_type.requires_receipt and not receipt:
            self.add_error("receipt", "Resit diperlukan untuk jenis claim ini.")
        if claim_type and amount and claim_date and self.employee and claim_type.max_amount_per_year:
            used = Claim.objects.filter(
                employee=self.employee, claim_type=claim_type,
                claim_date__year=claim_date.year, status__in=["approved", "paid"]
            ).aggregate(total=Sum("amount"))["total"] or 0
            if used + amount > claim_type.max_amount_per_year:
                self.add_error("amount", f"Had tahunan RM{claim_type.max_amount_per_year} telah dilampaui.")
        return cleaned

    def save(self, commit=True):
        obj = super().save(commit=False)
        obj.employee = self.employee
        if commit:
            obj.save()
        return obj
