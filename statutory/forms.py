from django import forms
from .models import CompanyStatutory, EmployeeStatutory


class CompanyForm(forms.ModelForm):
    class Meta:
        model = CompanyStatutory
        fields = ["company_name", "perkeso_employer_code", "mycoid_ssm", "epf_employer_no", "lhdn_employer_no", "lhdn_hq_no"]


class EmployeeStatutoryForm(forms.ModelForm):
    class Meta:
        model = EmployeeStatutory
        exclude = ["employee"]
