from django.conf import settings
from django.db import models
from core.models import Employee


class EmployeeProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="ess_profile")
    employee = models.OneToOneField(Employee, on_delete=models.CASCADE, related_name="ess_profile")

    class Meta:
        verbose_name = "Profil ESS"
        verbose_name_plural = "Profil ESS"

    def __str__(self):
        return f"{self.user.username} -> {self.employee.full_name}"
