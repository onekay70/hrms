from django.contrib import admin
from .models import DocumentCategory, EmployeeDocument, DocumentVersion, DocumentSignature, JobDocumentRequirement

@admin.register(DocumentCategory)
class DocumentCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "requires_expiry", "active")

@admin.register(EmployeeDocument)
class EmployeeDocumentAdmin(admin.ModelAdmin):
    list_display = ("employee", "title", "category", "version", "expiry_date", "requires_signature", "is_confidential")
    list_filter = ("category", "is_confidential", "requires_signature")

@admin.register(DocumentVersion)
class DocumentVersionAdmin(admin.ModelAdmin):
    list_display = ("document", "version_number", "uploaded_at", "uploaded_by")

@admin.register(DocumentSignature)
class DocumentSignatureAdmin(admin.ModelAdmin):
    list_display = ("document", "employee", "version_number", "signed_name", "signed_at")
    readonly_fields = ("file_hash", "signed_at", "ip_address")

@admin.register(JobDocumentRequirement)
class JobDocumentRequirementAdmin(admin.ModelAdmin):
    list_display = ("job_title", "category", "is_mandatory")
    list_filter = ("job_title", "is_mandatory")
