from django import forms
from .models import EmployeeDocument, DocumentVersion, JobDocumentRequirement


class DocumentForm(forms.ModelForm):
    class Meta:
        model = EmployeeDocument
        fields = ["employee", "category", "title", "file", "issue_date", "expiry_date", "notes", "is_confidential", "requires_signature"]
        widgets = {"issue_date": forms.DateInput(attrs={"type": "date"}), "expiry_date": forms.DateInput(attrs={"type": "date"}), "notes": forms.Textarea(attrs={"rows": 3})}
    def clean(self):
        cleaned = super().clean()
        category, expiry, issue = cleaned.get("category"), cleaned.get("expiry_date"), cleaned.get("issue_date")
        if category and category.requires_expiry and not expiry:
            self.add_error("expiry_date", "Tarikh luput diperlukan untuk kategori dokumen ini.")
        if issue and expiry and expiry < issue:
            self.add_error("expiry_date", "Tarikh luput tidak boleh lebih awal daripada tarikh dikeluarkan.")
        return cleaned


class DocumentVersionForm(forms.ModelForm):
    class Meta:
        model = DocumentVersion
        fields = ["file", "issue_date", "expiry_date", "notes"]
        widgets = {"issue_date": forms.DateInput(attrs={"type": "date"}), "expiry_date": forms.DateInput(attrs={"type": "date"}), "notes": forms.Textarea(attrs={"rows": 3})}


class JobDocumentRequirementForm(forms.ModelForm):
    class Meta:
        model = JobDocumentRequirement
        fields = ["job_title", "category", "is_mandatory", "notes"]
        widgets = {"notes": forms.Textarea(attrs={"rows": 3})}
