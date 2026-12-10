from datetime import date
from django.conf import settings
from django.db import models
from core.models import Employee


class DocumentCategory(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    requires_expiry = models.BooleanField(default=False)
    active = models.BooleanField(default=True)
    class Meta:
        ordering = ["name"]
        verbose_name = "Kategori Dokumen"
        verbose_name_plural = "Kategori Dokumen"
    def __str__(self): return self.name


class EmployeeDocument(models.Model):
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="documents")
    category = models.ForeignKey(DocumentCategory, on_delete=models.PROTECT, related_name="documents")
    title = models.CharField(max_length=200)
    file = models.FileField(upload_to="employee_documents/%Y/%m/")
    version = models.PositiveIntegerField(default=1)
    issue_date = models.DateField(null=True, blank=True)
    expiry_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    is_confidential = models.BooleanField(default=False, help_text="Jika ditanda, hanya HR boleh melihat dokumen ini.")
    requires_signature = models.BooleanField(default=False, help_text="Pekerja perlu menandatangani pengesahan dokumen.")
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ["expiry_date", "employee__first_name"]
        verbose_name = "Dokumen Pekerja"
        verbose_name_plural = "Dokumen Pekerja"
    @property
    def days_to_expiry(self):
        return None if not self.expiry_date else (self.expiry_date - date.today()).days
    @property
    def expiry_status(self):
        days = self.days_to_expiry
        if days is None: return "none"
        if days < 0: return "expired"
        if days <= 60: return "expiring"
        return "valid"
    @property
    def current_signature(self):
        return self.signatures.filter(version_number=self.version).first()
    @property
    def is_signed(self):
        return bool(self.current_signature)
    def __str__(self):
        return f"{self.employee.full_name} - {self.title}"


class DocumentVersion(models.Model):
    document = models.ForeignKey(EmployeeDocument, on_delete=models.CASCADE, related_name="versions")
    version_number = models.PositiveIntegerField()
    file = models.FileField(upload_to="employee_documents/versions/%Y/%m/")
    issue_date = models.DateField(null=True, blank=True)
    expiry_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        unique_together = ("document", "version_number")
        ordering = ["-version_number"]
    def __str__(self):
        return f"{self.document.title} v{self.version_number}"


class DocumentSignature(models.Model):
    document = models.ForeignKey(EmployeeDocument, on_delete=models.CASCADE, related_name="signatures")
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="document_signatures")
    version_number = models.PositiveIntegerField()
    signed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    signed_name = models.CharField(max_length=150)
    signed_at = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    file_hash = models.CharField(max_length=64, blank=True)
    class Meta:
        unique_together = ("document", "version_number")
        ordering = ["-signed_at"]
    def __str__(self):
        return f"{self.employee.full_name} - {self.document.title} v{self.version_number}"


class JobDocumentRequirement(models.Model):
    job_title = models.CharField(max_length=150)
    category = models.ForeignKey(DocumentCategory, on_delete=models.CASCADE, related_name="job_requirements")
    is_mandatory = models.BooleanField(default=True)
    notes = models.TextField(blank=True)
    class Meta:
        unique_together = ("job_title", "category")
        ordering = ["job_title", "category__name"]
        verbose_name = "Dokumen Wajib Jawatan"
        verbose_name_plural = "Dokumen Wajib Jawatan"
    def __str__(self):
        return f"{self.job_title} - {self.category.name}"
