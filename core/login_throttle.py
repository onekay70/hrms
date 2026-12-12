"""Had cubaan log masuk gagal supaya kata laluan tidak boleh diteka tanpa henti.

Kiraan disimpan dalam pangkalan data, jadi ia dikongsi oleh semua proses
pelayan dan kekal selepas pelayan dimulakan semula.
"""

import math
from datetime import timedelta

from django.utils import timezone

from .models import LoginFailure

TETAPAN_MINIT = 15  # Tempoh kiraan dan tempoh sekat.
HAD_PENGGUNA = 5  # Cubaan gagal bagi satu nama pengguna dari satu IP.
HAD_IP = 20  # Cubaan gagal dari satu IP, untuk semua nama pengguna.
SIMPAN_HARI = 1  # Baris lama dipadam selepas tempoh ini.


def ip_peminta(request):
    """Alamat IP peminta. X-Forwarded-For tidak dipercayai tanpa proksi sah."""
    return request.META.get("REMOTE_ADDR") or None


def _nama_pengguna(request):
    return (request.POST.get("username") or "").strip()[:150]


def _sejak():
    return timezone.now() - timedelta(minutes=TETAPAN_MINIT)


def _minit_tinggal(tertua):
    """Minit yang tinggal sebelum kiraan tertua keluar dari tetingkap."""
    baki = (tertua + timedelta(minutes=TETAPAN_MINIT) - timezone.now()).total_seconds()
    return max(1, math.ceil(baki / 60))


def minit_sekatan(request):
    """Pulangkan minit sekat jika peminta disekat, atau None jika tidak."""
    pengguna, ip = _nama_pengguna(request), ip_peminta(request)
    since = _sejak()
    gagal = LoginFailure.objects.filter(created_at__gte=since)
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
    LoginFailure.objects.create(username=_nama_pengguna(request), ip=ip_peminta(request))
    LoginFailure.objects.filter(
        created_at__lt=timezone.now() - timedelta(days=SIMPAN_HARI)
    ).delete()


def kosongkan_gagal(request):
    """Kiraan bermula semula selepas log masuk berjaya."""
    LoginFailure.objects.filter(
        username__iexact=_nama_pengguna(request), ip=ip_peminta(request)
    ).delete()
