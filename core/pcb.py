"""Anggaran PCB/MTD kaedah berkomputer LHDN (remunerasi biasa dan tambahan), pemastautin dan bukan pemastautin.

Jadual 1 diambil daripada Spesifikasi MTD 2026 LHDN. Ini ANGGARAN: tidak mengendalikan zakat,
CP38, TP1 (pelepasan tambahan), REP, pekerja pengetahuan, C-Suite atau pendapatan majikan terdahulu.
Jangan guna sebagai pengiraan rasmi tanpa pengesahan LHDN.
"""
from decimal import Decimal as D, ROUND_DOWN, ROUND_CEILING

ZERO = D("0")
INDIVIDUAL_RELIEF = D("9000")
SPOUSE_RELIEF = D("4000")
CHILD_RELIEF = D("2000")
EPF_RELIEF_CAP = D("4000")       # SEMAK: had pelepasan KWSP setahun mengikut spesifikasi semasa
SOCSO_EIS_RELIEF_CAP = D("350")  # SEMAK: had pelepasan SOCSO/EIS setahun
NON_RESIDENT_RATE = D("0.30")

# (bawah_eksklusif, atas_inklusif, M, R%, B kategori 1 & 3, B kategori 2)
TABLE_1 = [
    (5000, 20000, 5000, 1, -400, -800),
    (20000, 35000, 20000, 3, -250, -650),
    (35000, 50000, 35000, 6, 600, 600),
    (50000, 70000, 50000, 11, 1500, 1500),
    (70000, 100000, 70000, 19, 3700, 3700),
    (100000, 400000, 100000, 25, 9400, 9400),
    (400000, 600000, 400000, 26, 84400, 84400),
    (600000, 2000000, 600000, 28, 136400, 136400),
    (2000000, None, 2000000, 30, 528400, 528400),
]


def annual_tax(P, category=1):
    P = D(P)
    if P <= 5000:
        return ZERO
    for lower, upper, M, R, b13, b2 in TABLE_1:
        if P > lower and (upper is None or P <= upper):
            B = D(b2 if category == 2 else b13)
            return max((P - D(M)) * D(R) / D(100) + B, ZERO)
    return ZERO


def finalize(amount):
    """Potong ke 2 perpuluhan, kemudian bundar ke atas kepada 5 sen terdekat."""
    amount = D(amount).quantize(D("0.01"), rounding=ROUND_DOWN)
    return (amount / D("0.05")).to_integral_value(rounding=ROUND_CEILING) * D("0.05")


def estimate_pcb(normal_gross, epf_employee, bonus=0, bonus_epf=0, category=1, children=0, month=1,
                 ytd_gross=0, ytd_epf=0, ytd_pcb=0, ytd_lp=0, socso_eis_employee=0, resident=True):
    """Anggaran PCB bulan semasa. Nilai ytd_* ialah jumlah terkumpul sebelum bulan ini."""
    Y1, K1_in = D(normal_gross), D(epf_employee)
    Yt, Kt_in = D(bonus), D(bonus_epf)
    if not resident:
        return finalize(NON_RESIDENT_RATE * (Y1 + Yt))

    n = 12 - int(month)
    K = min(D(ytd_epf), EPF_RELIEF_CAP)
    K1 = min(K1_in, max(EPF_RELIEF_CAP - K, ZERO))
    K2 = min(K1_in, max(EPF_RELIEF_CAP - (K + K1), ZERO) / n) if n > 0 else ZERO
    Kt = min(Kt_in, max(EPF_RELIEF_CAP - (K + K1 + K2 * n), ZERO))

    lp1 = min(D(socso_eis_employee), max(SOCSO_EIS_RELIEF_CAP - D(ytd_lp), ZERO))
    deductions = (INDIVIDUAL_RELIEF + (SPOUSE_RELIEF if category == 2 else ZERO)
                  + CHILD_RELIEF * int(children) + D(ytd_lp) + lp1)

    P = (D(ytd_gross) - K) + (Y1 - K1) + (Y1 - K2) * n - deductions
    normal = max((annual_tax(P, category) - D(ytd_pcb)) / (n + 1), ZERO)
    normal_final = normal if normal >= 10 else ZERO

    additional = ZERO
    if Yt > 0:
        total_year_mtd = D(ytd_pcb) + normal * (n + 1)
        additional = max(annual_tax(P + Yt - Kt, category) - total_year_mtd, ZERO)
        if additional < 10:
            additional = ZERO
    return finalize(normal_final + additional)
