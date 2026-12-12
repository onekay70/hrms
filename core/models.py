from datetime import date
from django.conf import settings
from django.db import models


class Department(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    class Meta: ordering = ["name"]
    def __str__(self): return self.name


class Employee(models.Model):
    STATUS_CHOICES = [("active", "Aktif"), ("probation", "Percubaan"), ("resigned", "Berhenti")]
    GENDER_CHOICES = [("male", "Lelaki"), ("female", "Perempuan")]
    TAX_CATEGORY_CHOICES = [
        (1, "Kategori 1 - Bujang"),
        (2, "Kategori 2 - Berkahwin, pasangan tidak bekerja"),
        (3, "Kategori 3 - Berkahwin, pasangan bekerja"),
    ]
    emp_no = models.CharField(max_length=20, unique=True)
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    email = models.EmailField()
    phone = models.CharField(max_length=30, blank=True)
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True, related_name="employees")
    job_title = models.CharField(max_length=100)
    hire_date = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="active")
    basic_salary = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    annual_leave_override = models.PositiveIntegerField(null=True, blank=True)
    bank_name = models.CharField(max_length=100, blank=True)
    bank_account_name = models.CharField(max_length=150, blank=True)
    bank_account_no = models.CharField(max_length=50, blank=True)
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    is_foreign_worker = models.BooleanField(default=False, verbose_name="Pekerja asing")
    epf_member_before_1998 = models.BooleanField(default=False, verbose_name="Ahli KWSP sebelum 1998")
    tax_category = models.PositiveSmallIntegerField(choices=TAX_CATEGORY_CHOICES, default=1, verbose_name="Kategori PCB")
    children_count = models.PositiveSmallIntegerField(default=0, verbose_name="Bilangan anak")
    is_tax_resident = models.BooleanField(default=True, verbose_name="Pemastautin cukai")
    class Meta: ordering = ["first_name", "last_name"]
    @property
    def full_name(self): return f"{self.first_name} {self.last_name}"
    @property
    def years_of_service(self): return (date.today() - self.hire_date).days / 365.25
    @property
    def age(self):
        if not self.date_of_birth: return None
        today = date.today()
        return today.year - self.date_of_birth.year - ((today.month, today.day) < (self.date_of_birth.month, self.date_of_birth.day))
    @property
    def annual_leave_entitlement(self):
        if self.annual_leave_override is not None: return self.annual_leave_override
        y = self.years_of_service
        return 8 if y < 2 else 12 if y < 5 else 16
    @property
    def annual_leave_used(self):
        return sum(l.total_days for l in self.leave_requests.filter(status="approved", leave_type="annual", start_date__year=date.today().year))
    @property
    def annual_leave_balance(self): return self.annual_leave_entitlement - self.annual_leave_used
    @property
    def sick_leave_entitlement(self):
        y = self.years_of_service
        return 14 if y < 2 else 16 if y < 5 else 22
    @property
    def sick_leave_used(self):
        return sum(l.total_days for l in self.leave_requests.filter(status="approved", leave_type="medical", start_date__year=date.today().year))
    @property
    def sick_leave_balance(self): return max(0, self.sick_leave_entitlement - self.sick_leave_used)
    def __str__(self): return f"{self.emp_no} - {self.full_name}"


class LeaveRequest(models.Model):
    LEAVE_TYPES = [("annual", "Cuti Tahunan"), ("medical", "Cuti Sakit"), ("unpaid", "Cuti Tanpa Gaji"), ("emergency", "Cuti Kecemasan"), ("maternity", "Cuti Bersalin")]
    STATUS_CHOICES = [("pending", "Menunggu"), ("approved", "Diluluskan"), ("rejected", "Ditolak")]
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="leave_requests")
    leave_type = models.CharField(max_length=20, choices=LEAVE_TYPES)
    start_date = models.DateField()
    end_date = models.DateField()
    reason = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    applied_at = models.DateTimeField(auto_now_add=True)
    approved_by = models.ForeignKey("auth.User", on_delete=models.SET_NULL, null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    class Meta: ordering = ["-applied_at"]
    @property
    def total_days(self): return (self.end_date - self.start_date).days + 1
    def __str__(self): return f"{self.employee.full_name} - {self.get_leave_type_display()}"


class Attendance(models.Model):
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="attendance")
    date = models.DateField()
    check_in = models.TimeField(null=True, blank=True)
    check_out = models.TimeField(null=True, blank=True)
    notes = models.CharField(max_length=255, blank=True)
    class Meta:
        unique_together = ("employee", "date")
        ordering = ["-date", "employee__first_name"]
    def __str__(self): return f"{self.employee.full_name} - {self.date}"


class PayrollSettings(models.Model):
    epf_employee_rate = models.DecimalField(max_digits=5, decimal_places=2, default=11)
    epf_employer_rate = models.DecimalField(max_digits=5, decimal_places=2, default=13)
    socso_employee_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0.50)
    socso_employer_rate = models.DecimalField(max_digits=5, decimal_places=2, default=1.75)
    eis_employee_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0.20)
    eis_employer_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0.20)
    socso_wage_ceiling = models.DecimalField(max_digits=10, decimal_places=2, default=6000)
    eis_wage_ceiling = models.DecimalField(max_digits=10, decimal_places=2, default=6000)
    class Meta: verbose_name = "Tetapan Payroll"; verbose_name_plural = "Tetapan Payroll"
    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj
    def __str__(self): return "Tetapan Payroll"


class Payroll(models.Model):
    STATUS_CHOICES = [("draft", "Draf"), ("paid", "Dibayar")]
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="payrolls")
    month = models.DateField(help_text="Guna hari pertama bulan berkenaan.")
    basic_salary = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    allowance = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    overtime = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    bonus = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    claim_reimbursement = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    unpaid_leave_deduction = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    epf_employee = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    epf_employer = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    socso_employee = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    socso_employer = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    eis_employee = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    eis_employer = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    pcb_auto = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    pcb_adjustment = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    pcb = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    other_deduction = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    net_pay = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="draft")
    notes = models.TextField(blank=True)
    generated_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        unique_together = ("employee", "month")
        ordering = ["-month", "employee__first_name"]
    @property
    def gross_pay(self): return self.basic_salary + self.allowance + self.overtime + self.bonus
    @property
    def total_employee_deductions(self): return self.unpaid_leave_deduction + self.epf_employee + self.socso_employee + self.eis_employee + self.pcb + self.other_deduction
    def __str__(self): return f"{self.employee.full_name} - {self.month:%m/%Y}"


class ClaimType(models.Model):
    name = models.CharField(max_length=100, unique=True)
    max_amount_per_year = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    requires_receipt = models.BooleanField(default=True)
    active = models.BooleanField(default=True)
    class Meta: ordering = ["name"]
    def __str__(self): return self.name


class Claim(models.Model):
    STATUS_CHOICES = [("pending", "Menunggu"), ("approved", "Diluluskan"), ("rejected", "Ditolak"), ("paid", "Dibayar")]
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="claims")
    claim_type = models.ForeignKey(ClaimType, on_delete=models.PROTECT, related_name="claims")
    claim_date = models.DateField()
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    description = models.TextField()
    receipt = models.FileField(upload_to="receipts/%Y/%m/", blank=True, null=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    remarks = models.TextField(blank=True)
    submitted_at = models.DateTimeField(auto_now_add=True)
    reviewed_by = models.ForeignKey("auth.User", on_delete=models.SET_NULL, null=True, blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    payroll = models.ForeignKey(Payroll, on_delete=models.SET_NULL, null=True, blank=True, related_name="claims")
    class Meta: ordering = ["-submitted_at"]
    def __str__(self): return f"{self.employee.full_name} - {self.claim_type.name} - RM{self.amount}"


class Bonus(models.Model):
    CATEGORY_CHOICES = [("bonus", "Bonus"), ("incentive", "Insentif")]
    TYPE_CHOICES = [
        ("annual", "Bonus Tahunan"), ("performance", "Bonus Prestasi"),
        ("sales", "Insentif Jualan"), ("attendance", "Insentif Kehadiran"),
        ("referral", "Insentif Rujukan"), ("retention", "Bonus Kekal Khidmat"),
        ("adhoc", "Bonus Ad-hoc"),
    ]
    STATUS_CHOICES = [("pending", "Menunggu"), ("approved", "Diluluskan"), ("rejected", "Ditolak"), ("paid", "Dibayar")]
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="bonuses")
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default="bonus")
    bonus_type = models.CharField(max_length=30, choices=TYPE_CHOICES)
    title = models.CharField(max_length=150)
    period = models.DateField(help_text="Bulan bonus atau insentif dibayar.")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    reviewed_by = models.ForeignKey("auth.User", on_delete=models.SET_NULL, null=True, blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    payroll = models.ForeignKey(Payroll, on_delete=models.SET_NULL, null=True, blank=True, related_name="bonuses")
    submitted_at = models.DateTimeField(auto_now_add=True)
    class Meta: ordering = ["-period", "employee__first_name"]
    def __str__(self): return f"{self.employee.full_name} - {self.title} - RM{self.amount}"


class UserPreference(models.Model):
    """Keutamaan paparan yang disimpan pada akaun, bukan pada pelayar."""
    THEME_CHOICES = [("cerah", "Cerah"), ("gelap", "Gelap")]
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="preference")
    theme = models.CharField(max_length=10, choices=THEME_CHOICES, blank=True)
    class Meta:
        verbose_name = "Keutamaan Pengguna"
        verbose_name_plural = "Keutamaan Pengguna"
    def __str__(self): return f"{self.user} - {self.theme or 'ikut sistem'}"


class PasswordResetRequest(models.Model):
    """Permintaan set semula kata laluan. Dipakai untuk had permintaan."""
    ip = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    class Meta:
        verbose_name = "Permintaan Set Semula Kata Laluan"
        verbose_name_plural = "Permintaan Set Semula Kata Laluan"
        indexes = [models.Index(fields=["ip", "created_at"])]
    def __str__(self): return f"{self.ip} - {self.created_at:%d/%m/%Y %H:%M}"


class PasswordResetConfirmAttempt(models.Model):
    """Cubaan tetapkan kata laluan baharu. Dipakai untuk had cubaan."""
    ip = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    class Meta:
        verbose_name = "Cubaan Tetapkan Kata Laluan Baharu"
        verbose_name_plural = "Cubaan Tetapkan Kata Laluan Baharu"
        indexes = [models.Index(fields=["ip", "created_at"])]
    def __str__(self): return f"{self.ip} - {self.created_at:%d/%m/%Y %H:%M}"


class LoginFailure(models.Model):
    """Cubaan log masuk yang gagal. Dipakai untuk had cubaan."""
    username = models.CharField(max_length=150)
    ip = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    class Meta:
        verbose_name = "Cubaan Log Masuk Gagal"
        verbose_name_plural = "Cubaan Log Masuk Gagal"
        indexes = [models.Index(fields=["username", "created_at"]), models.Index(fields=["ip", "created_at"])]
    def __str__(self): return f"{self.username} - {self.ip} - {self.created_at:%d/%m/%Y %H:%M}"
