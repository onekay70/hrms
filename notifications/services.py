import logging

from django.conf import settings
from django.core.mail import send_mail

from .models import Notification

logger = logging.getLogger(__name__)


def notify(users, title, message="", url="", kind="info", dedupe_key=""):
    """Cipta notifikasi dalam sistem. Jika NOTIFICATIONS_EMAIL = True, hantar email juga."""
    created = 0
    seen = set()
    for user in users:
        if not user or user.pk in seen or not user.is_active:
            continue
        seen.add(user.pk)
        if dedupe_key and Notification.objects.filter(user=user, dedupe_key=dedupe_key).exists():
            continue
        Notification.objects.create(user=user, kind=kind, title=title, message=message, url=url, dedupe_key=dedupe_key)
        created += 1
        if getattr(settings, "NOTIFICATIONS_EMAIL", False) and user.email:
            try:
                send_mail(f"[HRMS] {title}", message or title, getattr(settings, "DEFAULT_FROM_EMAIL", None), [user.email], fail_silently=False)
            except Exception:
                logger.exception("Gagal hantar email notifikasi kepada %s", user.email)
    return created
