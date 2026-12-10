import logging

from django.conf import settings
from django.core.mail import EmailMessage

from hrcommon.utils import digits, employee_email
from .models import PayslipEmailLog
from .pdf import build_payslip_pdf

logger = logging.getLogger(__name__)


def company_name():
    try:
        from statutory.models import CompanyStatutory
        name = CompanyStatutory.load().company_name
    except Exception:
        name = ""
    return name or getattr(settings, "COMPANY_NAME", "Syarikat Anda")


def payslip_password(employee):
    try:
        info = employee.statutory
    except Exception:
        return None
    ic = digits(getattr(info, "ic_no", ""))
    return ic[-6:] if len(ic) >= 6 else None


def pdf_for(payroll, password=None):
    return build_payslip_pdf(payroll, company_name(), password=password)


def send_payslip(payroll, sent_by=None):
    employee = payroll.employee
    to = employee_email(employee)
    error = ""
    if not to:
        error = "Emel pekerja tiada."
    password = None
    if not error and getattr(settings, "PAYSLIP_EMAIL_PASSWORD_PROTECT", True):
        password = payslip_password(employee)
        if not password:
            error = "No. KP tiada: PDF tidak boleh dilindungi kata laluan."
    if not error:
        try:
            body = (f"Salam {getattr(employee, 'full_name', '')},\n\nSila lihat slip gaji untuk {payroll.month:%B %Y} yang dilampirkan.\n"
                    + ("Kata laluan PDF: 6 digit terakhir No. KP anda.\n" if password else "") + "\nTerima kasih,\nHR")
            msg = EmailMessage(f"Slip Gaji {payroll.month:%B %Y}", body, getattr(settings, "DEFAULT_FROM_EMAIL", None), [to])
            msg.attach(f"slip_gaji_{payroll.month:%Y_%m}.pdf", pdf_for(payroll, password), "application/pdf")
            msg.send(fail_silently=False)
        except Exception as exc:
            logger.exception("Gagal hantar slip gaji")
            error = str(exc)[:290]
    PayslipEmailLog.objects.create(payroll=payroll, to_email=to or "", success=not error, error=error, sent_by=sent_by)
    return (not error), error
