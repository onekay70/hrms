"""Jadual caruman statutori Malaysia (tanpa kebergantungan Django).

Sumber:
- EPF: Third Schedule, Part A (berkuat kuasa 1 Oktober 2025), KWSP.
- SOCSO: Jadual Ketiga Akta 4, siling gaji RM6,000 (1 Oktober 2024), PERKESO.
- EIS: Jadual Kedua Akta 800, siling gaji RM6,000 (1 Oktober 2024), PERKESO.
Semak jadual rasmi setiap kali ada pindaan.
"""
from decimal import Decimal, ROUND_CEILING

D = Decimal
ZERO = D("0")
WAGE_CEILING = D("6000")
EPF_LOW_LIMIT = D("5000")
EPF_TABLE_LIMIT = D("20000")
FOREIGN_EPF_RATE = D("0.02")

_SOCSO_SMALL = [
    (30, "0.40", "0.10", "0.30"), (50, "0.70", "0.20", "0.50"), (70, "1.10", "0.30", "0.80"),
    (100, "1.50", "0.40", "1.10"), (140, "2.10", "0.60", "1.50"), (200, "2.95", "0.85", "2.10"),
]
_EIS_SMALL = [(30, "0.05"), (50, "0.10"), (70, "0.15"), (100, "0.20"), (140, "0.25"), (200, "0.35")]


def _ceil_ringgit(value):
    return D(value).quantize(D("1"), rounding=ROUND_CEILING)


def _hundreds(wages):
    k = int((D(wages) / D(100)).to_integral_value(rounding=ROUND_CEILING))
    return max(3, min(k, 60))


def epf_contribution(wages, ordinary_wages=None):
    """Return (employer, employee) mengikut Third Schedule Part A."""
    wages = D(wages)
    if wages <= 10:
        return ZERO, ZERO
    ordinary = wages if ordinary_wages is None else D(ordinary_wages)
    if wages > EPF_TABLE_LIMIT:
        base, employer_rate = wages, D("0.12")
    else:
        step = D(20) if wages <= EPF_LOW_LIMIT else D(100)
        base = (wages / step).to_integral_value(rounding=ROUND_CEILING) * step
        employer_rate = D("0.13") if wages <= EPF_LOW_LIMIT else D("0.12")
    employee = _ceil_ringgit(base * D("0.11"))
    employer = _ceil_ringgit(base * employer_rate)
    if wages > EPF_LOW_LIMIT and ordinary <= EPF_LOW_LIMIT:
        employer = _ceil_ringgit(wages * D("0.13"))
    return employer, employee


def epf_foreign_contribution(wages):
    """Pekerja bukan warganegara (selain yang berdaftar sebelum 1 Ogos 1998): 2% majikan, 2% pekerja.
    Pembundaran ke ringgit seterusnya diandaikan sama seperti Third Schedule; sahkan dengan KWSP."""
    wages = D(wages)
    if wages <= 0:
        return ZERO, ZERO
    amount = _ceil_ringgit(wages * FOREIGN_EPF_RATE)
    return amount, amount


def socso_contribution(wages, age_60_or_above=False):
    """Return (employer, employee). Kategori 1 (bawah 60): Akta 4 Jenis Pertama. Kategori 2: majikan sahaja."""
    wages = D(wages)
    if wages <= 0:
        return ZERO, ZERO
    for upper, er, ee, er2 in _SOCSO_SMALL:
        if wages <= upper:
            return (D(er2), ZERO) if age_60_or_above else (D(er), D(ee))
    k = _hundreds(wages)
    employee = D("1.25") + (k - 3) * D("0.50")
    if k % 2:
        employer = D("4.35") + D((k - 3) // 2) * D("3.50")
        employer2 = D("3.10") + D((k - 3) // 2) * D("2.50")
    else:
        employer = D("6.15") + D((k - 4) // 2) * D("3.50")
        employer2 = D("4.40") + D((k - 4) // 2) * D("2.50")
    return (employer2, ZERO) if age_60_or_above else (employer, employee)


def eis_contribution(wages, age_60_or_above=False):
    """Return (employer, employee). EIS hanya untuk pekerja bawah 60 tahun."""
    wages = D(wages)
    if wages <= 0 or age_60_or_above:
        return ZERO, ZERO
    for upper, amount in _EIS_SMALL:
        if wages <= upper:
            return D(amount), D(amount)
    k = _hundreds(wages)
    amount = D("0.50") + (k - 3) * D("0.20")
    return amount, amount
