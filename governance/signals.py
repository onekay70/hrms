from datetime import date, datetime, time
from decimal import Decimal
from uuid import UUID
from django.db.models.signals import pre_save, post_save, post_delete
from django.dispatch import receiver
from core.models import Department, Employee, LeaveRequest, Attendance, Payroll, Claim, Bonus
from .middleware import get_current_request
from .models import AuditLog

AUDITED_MODELS = (Department, Employee, LeaveRequest, Attendance, Payroll, Claim, Bonus)
EXCLUDED_FIELDS = {"id"}


def snapshot(instance):
    data = {}
    for field in instance._meta.concrete_fields:
        if field.name in EXCLUDED_FIELDS:
            continue
        value = getattr(instance, field.attname, None)
        if isinstance(value, (Decimal, date, datetime, time, UUID)):
            value = str(value)
        elif hasattr(value, "name"):
            # FieldFile (contoh: resit claim) tidak boleh JSON. Simpan nama fail sahaja.
            value = str(getattr(value, "name", "") or "")
        data[field.name] = value
    return data


def write_log(instance, action, old_values=None, new_values=None):
    request = get_current_request()
    user = request.user if request and request.user.is_authenticated else None
    ip = request.META.get("REMOTE_ADDR") if request else None
    AuditLog.objects.create(
        user=user,
        action=action,
        model_name=instance._meta.verbose_name.title(),
        object_id=str(instance.pk or ""),
        description=str(instance),
        old_values=old_values or {},
        new_values=new_values or {},
        ip_address=ip,
    )


@receiver(pre_save)
def audit_pre_save(sender, instance, **kwargs):
    if sender not in AUDITED_MODELS or not instance.pk:
        return
    # Baca nilai lama dari pangkalan data. Snapshot instance sendiri
    # akan sama dengan nilai baru kerana objek sudah diubah.
    try:
        old_instance = sender.objects.get(pk=instance.pk)
    except sender.DoesNotExist:
        instance._audit_old_values = {}
        return
    instance._audit_old_values = snapshot(old_instance)


@receiver(post_save)
def audit_save(sender, instance, created, **kwargs):
    if sender not in AUDITED_MODELS:
        return
    if created:
        write_log(instance, "create", {}, snapshot(instance))
    else:
        old = getattr(instance, "_audit_old_values", {})
        write_log(instance, "update", old, snapshot(instance))


@receiver(post_delete)
def audit_delete(sender, instance, **kwargs):
    if sender in AUDITED_MODELS:
        write_log(instance, "delete", snapshot(instance), {})
