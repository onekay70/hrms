"""Had cubaan log masuk dan had permintaan set semula kata laluan.

Kiraan disimpan dalam pangkalan data, jadi ia dikongsi oleh semua proses
pelayan dan kekal selepas pelayan dimulakan semula.
"""

import math
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from .models import LoginFailure, PasswordResetConfirmAttempt, PasswordResetRequest

TETAPAN_MINIT = 15  # Tempoh kiraan dan tempoh sekat.
HAD_PENGGUNA = 5  # Cubaan gagal bagi satu nama pengguna dari satu IP.
HAD_IP = 20  # Cubaan gagal dari satu IP, untuk semua nama pengguna.
HAD_RESET = 5  # Permintaan set semula kata laluan dari satu IP.
HAD_CONFIRM = 5  # Cubaan sah tetapkan kata laluan baharu dari satu IP.
SIMPAN_HARI = 1  # Baris lama dipadam selepas tempoh ini.


def ip_peminta(request):
    """Alamat IP peminta.

    X-Forwarded-For hanya dipakai bila DJANGO_TRUST_X_FORWARDED_FOR=1, kerana
    pelanggan boleh menulis nilai palsu dalam header itu.
    """
    if getattr(settings, "TRUST_X_FORWARDED_FOR", False):
        maju = request.META.get("HTTP_X_FORWARDED_FOR", "")
        if maju:
            return maju.split(",")[0].strip() or None
    return request.META.get("REMOTE_ADDR") or None


def _nama_pengguna(request):
    return (request.POST.get("username") or "").strip()[:150]


def _sejak():
    return timezone.now() - timedelta(minutes=TETAPAN_MINIT)


def _minit_tinggal(tertua):
    """Minit yang tinggal sebelum kiraan tertua keluar dari tetingkap."""
    baki = (tertua + timedelta(minutes=TETAPAN_MINIT) - timezone.now()).total_seconds()
    return max(1, math.ceil(baki / 60))


def _buang_lama():
    lama = timezone.now() - timedelta(days=SIMPAN_HARI)
    LoginFailure.objects.filter(created_at__lt=lama).delete()
    PasswordResetRequest.objects.filter(created_at__lt=lama).delete()
    PasswordResetConfirmAttempt.objects.filter(created_at__lt=lama).delete()


def minit_sekatan(request):
    """Pulangkan minit sekat jika peminta disekat, atau None jika tidak."""
    pengguna, ip = _nama_pengguna(request), ip_peminta(request)
    since = _sejak()
    gagal = LoginFailure.objects.filter(created_at__gte=since)
    if ip is None and pengguna:
        baris = gagal.filter(username__iexact=pengguna)
        if baris.count() >= HAD_PENGGUNA:
            tertua = baris.order_by("created_at").values_list("created_at", flat=True).first()
            return _minit_tinggal(tertua)
        return None
    for penapis, had in (
        ({"username__iexact": pengguna, "ip": ip}, HAD_PENGGUNA),
        ({"ip": ip}, HAD_IP),
    ):
        if not all(penapis.values()):
            continue
        baris = gagal.filter(**penapis)
        if baris.count() >= had:
            tertua = baris.order_by("created_at").values_list("created_at", flat=True).first()
            return _minit_tinggal(tertua)
    return None


def rekod_gagal(request):
    """Simpan satu cubaan gagal dan buang baris lama."""
    ip = ip_peminta(request)
    if ip is None and _nama_pengguna(request) == "":
        _buang_lama()
        return
    LoginFailure.objects.create(username=_nama_pengguna(request), ip=ip)
    _buang_lama()


def kosongkan_gagal(request):
    """Kiraan bermula semula selepas log masuk berjaya."""
    LoginFailure.objects.filter(
        username__iexact=_nama_pengguna(request), ip=ip_peminta(request)
    ).delete()


def minit_sekatan_reset(request):
    """Pulangkan minit sekat jika IP ini terlalu banyak minta set semula."""
    ip = ip_peminta(request)
    if not ip:
        return None
    baris = PasswordResetRequest.objects.filter(ip=ip, created_at__gte=_sejak())
    if baris.count() >= HAD_RESET:
        tertua = baris.order_by("created_at").values_list("created_at", flat=True).first()
        return _minit_tinggal(tertua)
    return None


def rekod_reset(request):
    """Simpan satu permintaan set semula dan buang baris lama."""
    ip = ip_peminta(request)
    if ip is None:
        return
    PasswordResetRequest.objects.create(ip=ip)
    _buang_lama()


def minit_sekatan_confirm(request):
    """Pulangkan minit sekat jika IP ini terlalu banyak tetapkan kata laluan baharu."""
    ip = ip_peminta(request)
    if not ip:
        return None
    baris = PasswordResetConfirmAttempt.objects.filter(ip=ip, created_at__gte=_sejak())
    if baris.count() >= HAD_CONFIRM:
        tertua = baris.order_by("created_at").values_list("created_at", flat=True).first()
        return _minit_tinggal(tertua)
    return None


def rekod_confirm(request):
    """Simpan satu cubaan tetapkan kata laluan baharu dan buang baris lama."""
    ip = ip_peminta(request)
    if ip is None:
        return
    PasswordResetConfirmAttempt.objects.create(ip=ip)
    _buang_lama()
