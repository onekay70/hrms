from datetime import date
from django.conf import settings
from django.db import models
from core.models import Employee, Department


class OnboardingTemplate(models.Model):
    name = models.CharField(max_length=150)
    job_title = models.CharField(max_length=150, blank=True)
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True)
    description = models.TextField(blank=True)
    active = models.BooleanField(default=True)
    class Meta:
        ordering = ["name"]
        verbose_name = "Templat Onboarding"
        verbose_name_plural = "Templat Onboarding"
    def __str__(self): return self.name


class OnboardingTaskTemplate(models.Model):
    CATEGORY_CHOICES = [("hr", "HR"), ("it", "IT"), ("manager", "Manager"), ("document", "Dokumen"), ("training", "Latihan"), ("other", "Lain-lain")]
    ROLE_CHOICES = [("hr", "HR"), ("it", "IT"), ("manager", "Manager"), ("employee", "Pekerja")]
    template = models.ForeignKey(OnboardingTemplate, on_delete=models.CASCADE, related_name="tasks")
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default="other")
    assigned_role = models.CharField(max_length=20, choices=ROLE_CHOICES, default="hr")
    due_days = models.PositiveIntegerField(default=0, help_text="Jumlah hari selepas tarikh mula.")
    order = models.PositiveIntegerField(default=0)
    class Meta:
        ordering = ["order", "id"]
    def __str__(self): return self.title


class OnboardingCase(models.Model):
    STATUS_CHOICES = [("in_progress", "Sedang Berjalan"), ("completed", "Selesai"), ("cancelled", "Dibatalkan")]
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="onboarding_cases")
    template = models.ForeignKey(OnboardingTemplate, on_delete=models.SET_NULL, null=True, blank=True)
    start_date = models.DateField()
    target_completion_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="in_progress")
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    class Meta:
        ordering = ["-start_date"]
        verbose_name = "Onboarding Pekerja"
        verbose_name_plural = "Onboarding Pekerja"
    @property
    def total_tasks(self): return self.tasks.count()
    @property
    def completed_tasks(self): return self.tasks.filter(status="completed").count()
    @property
    def progress(self):
        return 0 if not self.total_tasks else round(self.completed_tasks * 100 / self.total_tasks)
    def __str__(self): return f"{self.employee.full_name} - {self.start_date}"


class OnboardingTask(models.Model):
    STATUS_CHOICES = [("pending", "Belum Selesai"), ("completed", "Selesai")]
    case = models.ForeignKey(OnboardingCase, on_delete=models.CASCADE, related_name="tasks")
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=20, choices=OnboardingTaskTemplate.CATEGORY_CHOICES, default="other")
    assigned_role = models.CharField(max_length=20, choices=OnboardingTaskTemplate.ROLE_CHOICES, default="hr")
    due_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    completed_at = models.DateTimeField(null=True, blank=True)
    completed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    notes = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=0)
    class Meta:
        ordering = ["order", "id"]
    def __str__(self): return self.title
