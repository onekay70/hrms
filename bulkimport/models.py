from django.conf import settings
from django.db import models


class ImportJob(models.Model):
    STATUS = [("previewed", "Pratonton"), ("committed", "Selesai")]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    target = models.CharField(max_length=30)
    filename = models.CharField(max_length=200)
    headers_json = models.TextField()
    rows_json = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS, default="previewed")
    summary = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Kerja Import"
        verbose_name_plural = "Kerja Import"
