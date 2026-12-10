from django.conf import settings
from django.db import models
from core.models import Department


class DepartmentManager(models.Model):
    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name="manager_assignments")
    manager = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="managed_departments")

    class Meta:
        unique_together = ("department", "manager")
        verbose_name = "Manager Jabatan"
        verbose_name_plural = "Manager Jabatan"

    def __str__(self):
        return f"{self.department.name} -> {self.manager.username}"


class AuditLog(models.Model):
    ACTION_CHOICES = [("create", "Cipta"), ("update", "Kemaskini"), ("delete", "Padam")]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    action = models.CharField(max_length=20, choices=ACTION_CHOICES)
    model_name = models.CharField(max_length=100)
    object_id = models.CharField(max_length=100, blank=True)
    description = models.TextField(blank=True)
    old_values = models.JSONField(default=dict, blank=True)
    new_values = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Audit Log"
        verbose_name_plural = "Audit Log"

    @property
    def changes(self):
        old = self.old_values or {}
        new = self.new_values or {}
        rows = []
        for key in sorted(set(old) | set(new)):
            if old.get(key) != new.get(key):
                rows.append({"field": key, "old": old.get(key), "new": new.get(key)})
        return rows

    def __str__(self):
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.action} {self.model_name}"
