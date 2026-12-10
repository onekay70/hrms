from django.apps import apps
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from django.urls import NoReverseMatch, reverse

from hrcommon.utils import hr_users, manager_users, user_for_employee
from .services import notify

DECIDED = ("approved", "rejected")


def _url(name, fallback="/"):
    try:
        return reverse(name)
    except NoReverseMatch:
        return fallback


def _watch(model_label, label_ms, url_name, employee_attr="employee"):
    try:
        model = apps.get_model(model_label)
    except LookupError:
        return

    @receiver(pre_save, sender=model, weak=False, dispatch_uid=f"notif_pre_{model_label}")
    def remember(sender, instance, **kwargs):
        old = sender.objects.filter(pk=instance.pk).values_list("status", flat=True).first() if instance.pk else None
        instance._old_status = old

    @receiver(post_save, sender=model, weak=False, dispatch_uid=f"notif_post_{model_label}")
    def announce(sender, instance, created, **kwargs):
        employee = getattr(instance, employee_attr, None)
        if employee is None:
            return
        status = str(getattr(instance, "status", "")).lower()
        name = getattr(employee, "full_name", str(employee))
        if created and status == "pending":
            recipients = list(manager_users(employee)) + list(hr_users())
            notify(recipients, f"{label_ms} baharu: {name}", f"{name} mengemukakan {label_ms.lower()} untuk kelulusan.",
                   _url(url_name), kind="approval")
        elif not created and status in DECIDED and getattr(instance, "_old_status", None) != status:
            text = "diluluskan" if status == "approved" else "ditolak"
            notify([user_for_employee(employee)], f"{label_ms} anda {text}", f"{label_ms} anda telah {text}.",
                   "/ess/", kind="decision")


_watch("core.LeaveRequest", "Permohonan cuti", "leave_list")
_watch("core.Claim", "Tuntutan claim", "claim_list")
_watch("leaveplus.LeaveRequestPlus", "Permohonan cuti khas", "leaveplus:approvals")
