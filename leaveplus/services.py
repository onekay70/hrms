from datetime import date, timedelta
from decimal import Decimal

from django.conf import settings
from django.db.models import Sum

from .models import CarryForward, LeaveRequestPlus

WEEKEND = getattr(settings, "LEAVEPLUS_WEEKEND_DAYS", (5, 6))  # 5=Sabtu, 6=Ahad
ACTIVE = ("pending", "approved")


def count_days(policy, start, end):
    if end < start:
        return Decimal("0")
    if policy.calendar_days:
        return Decimal((end - start).days + 1)
    days, cursor = 0, start
    while cursor <= end:
        if cursor.weekday() not in WEEKEND:
            days += 1
        cursor += timedelta(days=1)
    return Decimal(days)


def gender_of(employee):
    value = str(getattr(employee, "gender", "") or "").strip().lower()
    if value[:1] in ("f", "p", "w"):
        return "female"
    if value[:1] in ("m", "l"):
        return "male"
    return None


def service_months(employee, today=None):
    hired = getattr(employee, "hire_date", None)
    today = today or date.today()
    if not hired:
        return 0
    return (today.year - hired.year) * 12 + (today.month - hired.month) - (1 if today.day < hired.day else 0)


def carry_available(employee, end_date, exclude_pk=None):
    granted = CarryForward.objects.filter(employee=employee, expires_on__gte=end_date).aggregate(t=Sum("days"))["t"] or Decimal("0")
    used_qs = LeaveRequestPlus.objects.filter(employee=employee, policy__cap_type="carry", status__in=ACTIVE)
    if exclude_pk:
        used_qs = used_qs.exclude(pk=exclude_pk)
    used = used_qs.aggregate(t=Sum("days"))["t"] or Decimal("0")
    return granted - used


def validate_request(employee, policy, start, end, has_attachment, exclude_pk=None):
    errors = []
    days = count_days(policy, start, end)
    if end < start:
        return days, ["Tarikh tamat tidak boleh lebih awal daripada tarikh mula."]
    if days <= 0:
        errors.append("Tiada hari bekerja dalam tempoh yang dipilih.")
    if policy.gender != "any":
        gender = gender_of(employee)
        if gender is None:
            errors.append("Jantina pekerja belum diisi. Hubungi HR.")
        elif gender != policy.gender:
            errors.append(f"{policy.name} tidak terpakai untuk pekerja ini.")
    if policy.min_service_months and service_months(employee) < policy.min_service_months:
        errors.append(f"Memerlukan sekurang-kurangnya {policy.min_service_months} bulan perkhidmatan.")
    if policy.requires_document and not has_attachment:
        errors.append("Dokumen sokongan diperlukan (contoh: surat sah doktor atau sijil kelahiran).")
    if policy.cap_type == "per_request" and policy.entitlement_days is not None and days > policy.entitlement_days:
        errors.append(f"Maksimum {policy.entitlement_days} hari bagi setiap permohonan.")
    if policy.lifetime_limit:
        used = LeaveRequestPlus.objects.filter(employee=employee, policy=policy, status__in=ACTIVE)
        if exclude_pk:
            used = used.exclude(pk=exclude_pk)
        if used.count() >= policy.lifetime_limit:
            errors.append(f"Had {policy.lifetime_limit} permohonan sepanjang perkhidmatan telah dicapai.")
    if policy.cap_type == "carry":
        available = carry_available(employee, end, exclude_pk)
        if days > available:
            errors.append(f"Baki cuti bawa hadapan tidak mencukupi (baki sah: {available} hari).")
    overlap = LeaveRequestPlus.objects.filter(employee=employee, status__in=ACTIVE, start_date__lte=end, end_date__gte=start)
    if exclude_pk:
        overlap = overlap.exclude(pk=exclude_pk)
    if overlap.exists():
        errors.append("Tarikh bertindih dengan permohonan cuti khas lain.")
    return days, errors


def unpaid_leave_days(employee, year, month):
    """Hari cuti tanpa gaji diluluskan dalam bulan tertentu. Gunakan dengan payroll.unpaid_leave_amount()."""
    first = date(year, month, 1)
    last = date(year + (month == 12), (month % 12) + 1, 1) - timedelta(days=1)
    total = Decimal("0")
    for r in LeaveRequestPlus.objects.filter(employee=employee, status="approved", policy__paid=False,
                                             start_date__lte=last, end_date__gte=first).select_related("policy"):
        total += count_days(r.policy, max(r.start_date, first), min(r.end_date, last))
    return total
