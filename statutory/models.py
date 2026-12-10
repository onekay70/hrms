from django.db import models


class CompanyStatutory(models.Model):
    company_name = models.CharField(max_length=200, blank=True)
    perkeso_employer_code = models.CharField("Kod Majikan PERKESO", max_length=12, blank=True)
    mycoid_ssm = models.CharField("No. MyCoID/SSM", max_length=20, blank=True)
    epf_employer_no = models.CharField("No. Majikan KWSP", max_length=20, blank=True)
    lhdn_employer_no = models.CharField("No. Majikan LHDN (E)", max_length=20, blank=True)
    lhdn_hq_no = models.CharField("No. Majikan LHDN Ibu Pejabat", max_length=20, blank=True, help_text="Kosongkan jika sama dengan No. Majikan.")
    bank_format = models.CharField(max_length=20, default="generic")

    class Meta:
        verbose_name = "Maklumat Statutori Syarikat"
        verbose_name_plural = "Maklumat Statutori Syarikat"

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def __str__(self):
        return self.company_name or "Maklumat Statutori Syarikat"


class EmployeeStatutory(models.Model):
    employee = models.OneToOneField("core.Employee", on_delete=models.CASCADE, related_name="statutory")
    ic_no = models.CharField("No. KP (baharu)", max_length=20, blank=True)
    passport_no = models.CharField("No. Pasport", max_length=12, blank=True)
    country_code = models.CharField("Kod Negara (2 huruf)", max_length=2, blank=True)
    is_foreign = models.BooleanField("Pekerja asing", default=False)
    socso_foreign_no = models.CharField("No. SSFW/SSFDW PERKESO", max_length=12, blank=True)
    epf_member_no = models.CharField("No. Ahli KWSP", max_length=20, blank=True)
    tax_ref_no = models.CharField("No. Rujukan Cukai", max_length=20, blank=True)
    tax_wife_code = models.CharField("Kod isteri (0-9)", max_length=1, default="0")
    bank_name = models.CharField("Bank", max_length=60, blank=True)
    bank_account_no = models.CharField("No. Akaun Bank", max_length=30, blank=True)

    class Meta:
        verbose_name = "Maklumat Statutori Pekerja"
        verbose_name_plural = "Maklumat Statutori Pekerja"

    def __str__(self):
        return f"{self.employee}"
