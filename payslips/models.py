from django.conf import settings
from django.db import models


class PayslipEmailLog(models.Model):
    payroll = models.ForeignKey("core.Payroll", on_delete=models.CASCADE, related_name="+")
    to_email = models.CharField(max_length=200, blank=True)
    success = models.BooleanField(default=False)
    error = models.CharField(max_length=300, blank=True)
    sent_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    sent_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-sent_at"]
        verbose_name = "Log Emel Slip Gaji"
        verbose_name_plural = "Log Emel Slip Gaji"
