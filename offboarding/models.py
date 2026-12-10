from datetime import date
from decimal import Decimal
from django.conf import settings
from django.db import models
from core.models import Employee

CATEGORY_CHOICES = [("hr", "HR"), ("it", "IT"), ("manager", "Manager"), ("finance", "Kewangan"), ("asset", "Aset"), ("other", "Lain-lain")]
ROLE_CHOICES = [("hr", "HR"), ("it", "IT"), ("manager", "Manager"), ("finance", "Kewangan"), ("employee", "Pekerja")]


class OffboardingTaskTemplate(models.Model):
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default="other")
    assigned_role = models.CharField(max_length=20, choices=ROLE_CHOICES, default="hr")
    due_days_before_last_day = models.PositiveIntegerField(default=0, help_text="Berapa hari sebelum hari terakhir bekerja.")
    order = models.PositiveIntegerField(default=0)
    active = models.BooleanField(default=True)
    class Meta:
        ordering = ["order", "id"]
        verbose_name = "Templat Tugasan Offboarding"
        verbose_name_plural = "Templat Tugasan Offboarding"
    def __str__(self): return self.title


class OffboardingCase(models.Model):
    REASON_CHOICES = [("resignation", "Peletakan Jawatan"), ("contract_end", "Tamat Kontrak"), ("termination", "Penamatan Perkhidmatan"), ("retirement", "Persaraan"), ("other", "Lain-lain")]
    STATUS_CHOICES = [("in_progress", "Sedang Berjalan"), ("completed", "Selesai"), ("cancelled", "Dibatalkan")]
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="offboarding_cases")
    reason = models.CharField(max_length=20, choices=REASON_CHOICES, default="resignation")
    notice_date = models.DateField(help_text="Tarikh notis diterima.")
    last_working_day = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="in_progress")
    exit_interview_notes = models.TextField(blank=True)
    rehire_eligible = models.BooleanField(default=True)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    class Meta:
        ordering = ["-last_working_day"]
        verbose_name = "Offboarding Pekerja"
        verbose_name_plural = "Offboarding Pekerja"
    @property
    def total_tasks(self): return self.tasks.count()
    @property
    def completed_tasks(self): return self.tasks.filter(status="completed").count()
    @property
    def progress(self): return 0 if not self.total_tasks else round(self.completed_tasks * 100 / self.total_tasks)
    @property
    def unused_annual_leave(self):
        return max(0, self.employee.annual_leave_balance)
    @property
    def estimated_daily_rate(self):
        return (Decimal(str(self.employee.basic_salary)) / Decimal("26")).quantize(Decimal("0.01"))
    @property
    def estimated_leave_encashment(self):
        return (self.estimated_daily_rate * Decimal(self.unused_annual_leave)).quantize(Decimal("0.01"))
    def __str__(self): return f"{self.employee.full_name} - {self.last_working_day}"


class OffboardingTask(models.Model):
    STATUS_CHOICES = [("pending", "Belum Selesai"), ("completed", "Selesai")]
    case = models.ForeignKey(OffboardingCase, on_delete=models.CASCADE, related_name="tasks")
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default="other")
    assigned_role = models.CharField(max_length=20, choices=ROLE_CHOICES, default="hr")
    due_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    completed_at = models.DateTimeField(null=True, blank=True)
    completed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    notes = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=0)
    class Meta:
        ordering = ["order", "id"]
    def __str__(self): return self.title
