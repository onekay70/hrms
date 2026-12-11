from django.contrib import admin
from unfold.admin import ModelAdmin
from .models import ImportJob

@admin.register(ImportJob)
class ImportJobAdmin(ModelAdmin):
    list_display = ("target", "filename", "status", "summary", "user", "created_at")
