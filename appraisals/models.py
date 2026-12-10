from decimal import Decimal
from django.conf import settings
from django.db import models
from core.models import Employee

CATEGORY_CHOICES = [("kpi", "KPI"), ("competency", "Kompetensi"), ("values", "Nilai Company")]
STATUS_CHOICES = [
    ("self_review", "Penilaian Kendiri"),
    ("manager_review", "Penilaian Manager"),
    ("hr_review", "Semakan HR"),
    ("completed", "Selesai"),
]
RECOMMENDATION_CHOICES = [
    ("none", "Tiada"), ("increment", "Cadangan Increment"), ("bonus", "Cadangan Bonus"),
    ("promotion", "Cadangan Kenaikan Pangkat"), ("training", "Perlu Latihan"), ("pip", "Pelan Penambahbaikan Prestasi"),
]


def rating_for(score):
    if score is None:
        return ""
    if score >= Decimal("4.5"): return "Cemerlang"
    if score >= Decimal("3.5"): return "Melebihi Jangkaan"
    if score >= Decimal("2.5"): return "Memenuhi Jangkaan"
    if score >= Decimal("1.5"): return "Perlu Penambahbaikan"
    return "Tidak Memuaskan"


class AppraisalCriterion(models.Model):
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default="competency")
    weight = models.DecimalField(max_digits=5, decimal_places=2, default=10)
    order = models.PositiveIntegerField(default=0)
    active = models.BooleanField(default=True)
    class Meta:
        ordering = ["order", "id"]
        verbose_name = "Kriteria Penilaian"
        verbose_name_plural = "Kriteria Penilaian"
    def __str__(self): return self.name


class AppraisalCycle(models.Model):
    STATUS = [("draft", "Draf"), ("open", "Dibuka"), ("closed", "Ditutup")]
    name = models.CharField(max_length=150)
    start_date = models.DateField()
    end_date = models.DateField()
    self_review_deadline = models.DateField(null=True, blank=True)
    manager_review_deadline = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS, default="draft")
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["-start_date"]
        verbose_name = "Kitaran Penilaian"
        verbose_name_plural = "Kitaran Penilaian"
    def __str__(self): return self.name


class Appraisal(models.Model):
    cycle = models.ForeignKey(AppraisalCycle, on_delete=models.CASCADE, related_name="appraisals")
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="appraisals")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="self_review")
    self_comment = models.TextField(blank=True)
    manager_comment = models.TextField(blank=True)
    hr_comment = models.TextField(blank=True)
    overall_score = models.DecimalField(max_digits=4, decimal_places=2, null=True, blank=True)
    rating = models.CharField(max_length=50, blank=True)
    recommendation = models.CharField(max_length=20, choices=RECOMMENDATION_CHOICES, default="none")
    manager_reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    self_submitted_at = models.DateTimeField(null=True, blank=True)
    manager_submitted_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    class Meta:
        unique_together = ("cycle", "employee")
        ordering = ["cycle", "employee__first_name"]
        verbose_name = "Penilaian Prestasi"
        verbose_name_plural = "Penilaian Prestasi"
    def compute_score(self):
        total_weight, total = Decimal("0"), Decimal("0")
        for s in self.scores.all():
            if s.manager_score:
                total_weight += s.weight
                total += s.weight * Decimal(s.manager_score)
        if not total_weight:
            return None
        return (total / total_weight).quantize(Decimal("0.01"))
    def __str__(self): return f"{self.employee.full_name} - {self.cycle.name}"


class AppraisalScore(models.Model):
    appraisal = models.ForeignKey(Appraisal, on_delete=models.CASCADE, related_name="scores")
    criterion_name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default="competency")
    weight = models.DecimalField(max_digits=5, decimal_places=2, default=10)
    self_score = models.PositiveSmallIntegerField(null=True, blank=True)
    manager_score = models.PositiveSmallIntegerField(null=True, blank=True)
    self_comment = models.TextField(blank=True)
    manager_comment = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=0)
    class Meta:
        ordering = ["order", "id"]
    def __str__(self): return f"{self.appraisal} - {self.criterion_name}"
