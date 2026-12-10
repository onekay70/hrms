"""Pembina fail penyerahan statutori (tanpa kebergantungan Django).

Format:
- PERKESO: Employers' Circular No. 1 of 2026, Appendix 1 (gabungan Akta 4 + Akta 800), 278 aksara setiap baris.
- LHDN CP39 (e-Data PCB): Header 57 aksara, Detail 136 aksara; nama fail xxxxxxxxxxmm_yyyy.txt.
- KWSP e-Caruman CSV: lajur B=No. IC, D=Upah, E=Syer majikan, F=Syer pekerja. Lajur A dan C diandaikan
  No. Ahli dan Nama. SAHKAN dengan fail contoh dalam i-Akaun sebelum penyerahan pertama.
"""
import csv
import io
from decimal import Decimal, ROUND_CEILING, ROUND_HALF_UP

D = Decimal
EPF_HEADER = ["No Ahli KWSP", "No KP", "Nama", "Upah", "Syer Majikan", "Syer Pekerja"]


class BuildError(ValueError):
    pass


def digits(value):
    return "".join(ch for ch in str(value or "") if ch.isdigit())


def num(value, width, decimals=2):
    """Angka sebelah kanan, diisi sifar, tanpa titik perpuluhan (RM900.00 -> 00090000 jika width=8)."""
    scaled = (D(str(value)) * (D(10) ** decimals)).quantize(D("1"), rounding=ROUND_HALF_UP)
    if scaled < 0:
        raise BuildError("Jumlah negatif tidak dibenarkan dalam fail statutori.")
    text = str(int(scaled)).zfill(width)
    if len(text) > width:
        raise BuildError(f"Jumlah {value} melebihi {width} digit.")
    return text


def text(value, width, upper=False):
    value = " ".join(str(value or "").split())
    return (value.upper() if upper else value)[:width].ljust(width)


# ---------- PERKESO ----------
def perkeso_line(employer_code, mycoid, identification, name, month, year, salary,
                 socso_employer, socso_employee, eis_employer, eis_employee, skbbk_employee=None):
    if not employer_code:
        raise BuildError("Kod majikan PERKESO tiada.")
    if not identification:
        raise BuildError("No. pengenalan tiada.")
    skbbk = " " * 6 if skbbk_employee is None else num(skbbk_employee, 6)
    line = (text(employer_code, 12) + text(mycoid, 20) + text(identification, 12) + text(name, 150, upper=True)
            + f"{int(month):02d}{int(year):04d}" + num(salary, 14) + num(socso_employer, 6) + num(socso_employee, 6)
            + num(eis_employer, 6) + num(eis_employee, 6) + skbbk + " " * 14 + " " * 20)
    assert len(line) == 278
    return line


# ---------- LHDN CP39 ----------
def normalize_employer_no(value):
    d = digits(value)
    if not d:
        raise BuildError("No. majikan LHDN tiada.")
    return d.zfill(10)[-10:]


def normalize_tax_ref(value):
    d = digits(value)
    return d.zfill(10)[-10:] if d else "0" * 10


def cp39_header(employer_hq_no, employer_no, year, month, total_mtd, mtd_records, total_cp38=0, cp38_records=0):
    line = ("H" + normalize_employer_no(employer_hq_no) + normalize_employer_no(employer_no) + f"{int(year):04d}{int(month):02d}"
            + num(total_mtd, 10) + num(mtd_records, 5, 0) + num(total_cp38, 10) + num(cp38_records, 5, 0))
    assert len(line) == 57
    return line


def cp39_detail(tax_ref_no, wife_code, name, new_ic, passport, country_code, mtd, cp38, employee_no):
    new_ic = digits(new_ic)
    if new_ic and len(new_ic) != 12:
        raise BuildError("No. KP baharu mesti 12 digit.")
    if not new_ic and not passport:
        raise BuildError("No. KP atau pasport diperlukan.")
    line = ("D" + normalize_tax_ref(tax_ref_no) + (str(wife_code or "0")[:1] or "0") + text(name, 60, upper=True)
            + " " * 12 + text(new_ic, 12) + text(passport, 12, upper=True) + text(country_code, 2, upper=True)
            + num(mtd, 8) + num(cp38, 8) + text(employee_no, 10))
    assert len(line) == 136
    return line


def cp39_filename(employer_no, year, month):
    return f"{normalize_employer_no(employer_no)}{int(month):02d}_{int(year):04d}.txt"


# ---------- KWSP ----------
def format_ic(value):
    d = digits(value)
    return f"{d[:6]}-{d[6:8]}-{d[8:]}" if len(d) == 12 else str(value or "")


def whole_ringgit(value):
    return int(D(str(value)).quantize(D("1"), rounding=ROUND_CEILING))


def epf_csv(rows, header=False):
    """rows: iterable of (member_no, ic, name, wages, employer, employee)."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\r\n")
    if header:
        writer.writerow(EPF_HEADER)
    for member_no, ic, name, wages, employer, employee in rows:
        writer.writerow([member_no or "", format_ic(ic), str(name).upper(), f"{D(str(wages)):.2f}",
                         whole_ringgit(employer), whole_ringgit(employee)])
    return out.getvalue()


# ---------- Bank (generik) ----------
def bank_generic_csv(rows):
    """rows: iterable of (bank_name, account_no, account_name, amount, reference)."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\r\n")
    writer.writerow(["Bank", "No Akaun", "Nama Penerima", "Jumlah (RM)", "Rujukan"])
    for bank, account, name, amount, reference in rows:
        writer.writerow([bank, digits(account), str(name).upper(), f"{D(str(amount)):.2f}", reference])
    return out.getvalue()


BANK_FORMATS = {"generic": ("CSV Generik", bank_generic_csv)}
