from django.conf import settings
from django.db import models

LEVEL_CHOICES = [("hr", "Tahap HR"), ("manager", "Tahap Manager"), ("employee", "Tahap Pekerja")]
ACCESS_CHOICES = [("view", "Lihat"), ("manage", "Urus")]


class Role(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.CharField(max_length=255, blank=True)
    base_level = models.CharField(max_length=20, choices=LEVEL_CHOICES, default="employee")
    is_system = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["-is_system", "name"]
        verbose_name = "Peranan"
        verbose_name_plural = "Peranan"
    def __str__(self): return self.name


class RolePermission(models.Model):
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name="permissions")
    module = models.CharField(max_length=50)
    access = models.CharField(max_length=10, choices=ACCESS_CHOICES)
    class Meta:
        unique_together = ("role", "module")
        verbose_name = "Kebenaran Peranan"
        verbose_name_plural = "Kebenaran Peranan"
    def __str__(self): return f"{self.role} - {self.module}:{self.access}"


class UserRole(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="rbac_role")
    role = models.ForeignKey(Role, on_delete=models.PROTECT, related_name="assignments")
    assigned_at = models.DateTimeField(auto_now=True)
    class Meta:
        verbose_name = "Peranan Pengguna"
        verbose_name_plural = "Peranan Pengguna"
    def __str__(self): return f"{self.user} -> {self.role}"
