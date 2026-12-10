from django.conf import settings
from django.db import models

CAP_CHOICES = [("per_request", "Had setiap permohonan"), ("none", "Tiada had tetap"), ("carry", "Daripada baki bawa hadapan")]
GENDER_CHOICES = [("any", "Semua"), ("female", "Perempuan sahaja"), ("male", "Lelaki sahaja")]
STATUS_CHOICES = [("pending", "Menunggu"), ("approved", "Diluluskan"), ("rejected", "Ditolak"), ("cancelled", "Dibatalkan")]


class LeavePolicy(models.Model):
    code = models.SlugField(unique=True)
    name = models.CharField(max_length=100)
    cap_type = models.CharField(max_length=20, choices=CAP_CHOICES, default="none")
    entitlement_days = models.DecimalField(max_digits=6, decimal_places=1, null=True, blank=True)
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES, default="any")
    paid = models.BooleanField(default=True)
    calendar_days = models.BooleanField(default=False, help_text="Kira hari kalendar termasuk hujung minggu dan cuti umum.")
    min_service_months = models.PositiveIntegerField(default=0)
    lifetime_limit = models.PositiveIntegerField(null=True, blank=True, help_text="Bilangan maksimum permohonan sepanjang perkhidmatan.")
    requires_document = models.BooleanField(default=False)
    note = models.CharField(max_length=300, blank=True)
    active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Polisi Cuti"
        verbose_name_plural = "Polisi Cuti"
        ordering = ["name"]

    def __str__(self):
        return self.name


class LeaveRequestPlus(models.Model):
    employee = models.ForeignKey("core.Employee", on_delete=models.CASCADE, related_name="leaveplus_requests")
    policy = models.ForeignKey(LeavePolicy, on_delete=models.PROTECT, related_name="requests")
    start_date = models.DateField()
    end_date = models.DateField()
    days = models.DecimalField(max_digits=6, decimal_places=1)
    reason = models.TextField(blank=True)
    attachment = models.FileField(upload_to="leaveplus/%Y/%m/", blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    decided_at = models.DateTimeField(null=True, blank=True)
    decision_note = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Permohonan Cuti Khas"
        verbose_name_plural = "Permohonan Cuti Khas"

    def __str__(self):
        return f"{self.employee} - {self.policy} ({self.start_date})"


class CarryForward(models.Model):
    employee = models.ForeignKey("core.Employee", on_delete=models.CASCADE, related_name="carry_forwards")
    from_year = models.PositiveIntegerField()
    days = models.DecimalField(max_digits=5, decimal_places=1)
    expires_on = models.DateField()
    note = models.CharField(max_length=200, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("employee", "from_year")
        ordering = ["-from_year"]
        verbose_name = "Cuti Bawa Hadapan"
        verbose_name_plural = "Cuti Bawa Hadapan"

    def __str__(self):
        return f"{self.employee} - {self.days} hari dari {self.from_year}"
