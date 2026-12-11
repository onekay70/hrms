from datetime import datetime
from django import forms
from django.db.models import Sum
from .models import Department, Employee, LeaveRequest, Attendance, Payroll, Claim, Bonus

class DepartmentForm(forms.ModelForm):
    class Meta:
        model = Department
        fields = ["name", "description"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}

class EmployeeForm(forms.ModelForm):
    class Meta:
        model = Employee
        fields = ["emp_no", "first_name", "last_name", "email", "phone", "department", "job_title", "hire_date", "status", "basic_salary", "annual_leave_override", "gender", "date_of_birth", "is_foreign_worker", "epf_member_before_1998", "tax_category", "children_count", "is_tax_resident", "bank_name", "bank_account_name", "bank_account_no"]
        widgets = {"hire_date": forms.DateInput(attrs={"type": "date"}), "date_of_birth": forms.DateInput(attrs={"type": "date"}), "basic_salary": forms.NumberInput(attrs={"step": "0.01"})}
        labels = {
            "emp_no": "No. pekerja", "first_name": "Nama pertama", "last_name": "Nama akhir",
            "email": "E-mel", "phone": "No. telefon", "department": "Jabatan", "job_title": "Jawatan",
            "hire_date": "Tarikh mula kerja", "status": "Status", "basic_salary": "Gaji asas (RM)",
            "annual_leave_override": "Kelayakan cuti tahunan (hari, kosongkan untuk auto)", "gender": "Jantina",
            "date_of_birth": "Tarikh lahir", "bank_name": "Nama bank", "bank_account_name": "Nama pemegang akaun",
            "bank_account_no": "No. akaun bank",
        }

class LeaveRequestForm(forms.ModelForm):
    class Meta:
        model = LeaveRequest
        fields = ["employee", "leave_type", "start_date", "end_date", "reason"]
        widgets = {"start_date": forms.DateInput(attrs={"type": "date"}), "end_date": forms.DateInput(attrs={"type": "date"}), "reason": forms.Textarea(attrs={"rows": 3})}
    def clean(self):
        cleaned = super().clean()
        start, end = cleaned.get("start_date"), cleaned.get("end_date")
        if start and end and end < start:
            raise forms.ValidationError("Tarikh tamat tidak boleh lebih awal daripada tarikh mula.")
        return cleaned

class AttendanceForm(forms.Form):
    employee = forms.ModelChoiceField(queryset=Employee.objects.filter(status__in=["active", "probation"]))

class PayrollGenerateForm(forms.Form):
    month = forms.CharField(label="Bulan payroll", widget=forms.TextInput(attrs={"type": "month", "class": "form-control"}))
    def clean_month(self):
        try: return datetime.strptime(self.cleaned_data["month"], "%Y-%m").date()
        except ValueError: raise forms.ValidationError("Sila pilih bulan yang sah.")

class PayrollEditForm(forms.ModelForm):
    class Meta:
        model = Payroll
        fields = ["allowance", "overtime", "bonus", "claim_reimbursement", "unpaid_leave_deduction", "pcb_adjustment", "other_deduction", "status", "notes"]
        widgets = {"notes": forms.Textarea(attrs={"rows": 2})}
        labels = {
            "allowance": "Elaun (RM)", "overtime": "Kerja lebih masa (RM)", "bonus": "Bonus (RM)",
            "claim_reimbursement": "Bayaran balik claim (RM)", "unpaid_leave_deduction": "Potongan cuti tanpa gaji (RM)",
            "pcb_adjustment": "Pelarasan PCB (RM)", "other_deduction": "Potongan lain (RM)",
            "status": "Status", "notes": "Catatan",
        }

class ClaimForm(forms.ModelForm):
    class Meta:
        model = Claim
        fields = ["employee", "claim_type", "claim_date", "amount", "description", "receipt"]
        widgets = {"claim_date": forms.DateInput(attrs={"type": "date"}), "description": forms.Textarea(attrs={"rows": 3}), "amount": forms.NumberInput(attrs={"step": "0.01"})}
    def clean(self):
        cleaned = super().clean()
        claim_type, receipt = cleaned.get("claim_type"), cleaned.get("receipt")
        employee, amount, claim_date = cleaned.get("employee"), cleaned.get("amount"), cleaned.get("claim_date")
        if claim_type and claim_type.requires_receipt and not receipt:
            self.add_error("receipt", "Resit diperlukan untuk jenis claim ini.")
        if claim_type and employee and amount and claim_date and claim_type.max_amount_per_year:
            used = Claim.objects.filter(employee=employee, claim_type=claim_type, claim_date__year=claim_date.year, status__in=["approved", "paid"]).aggregate(total=Sum("amount"))["total"] or 0
            if used + amount > claim_type.max_amount_per_year:
                self.add_error("amount", f"Had tahunan RM{claim_type.max_amount_per_year} telah dilampaui.")
        return cleaned

class BonusForm(forms.ModelForm):
    class Meta:
        model = Bonus
        fields = ["employee", "category", "bonus_type", "title", "period", "amount", "description"]
        widgets = {"period": forms.DateInput(attrs={"type": "date"}), "amount": forms.NumberInput(attrs={"step": "0.01"}), "description": forms.Textarea(attrs={"rows": 3})}
