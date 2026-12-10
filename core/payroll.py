from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from .pcb import estimate_pcb
from .statutory import epf_contribution, epf_foreign_contribution, socso_contribution, eis_contribution

# Tetapkan False jika KWSP/akauntan mengesahkan overtime dikecualikan daripada upah EPF.
EPF_INCLUDE_OVERTIME = True
# Pekerja asing: SOCSO caruman majikan sahaja dan tiada EIS. SEMAK dengan PERKESO sebelum guna.
FOREIGN_SOCSO_EMPLOYER_ONLY = True
# Akta Kerja 1955: kadar biasa sehari = gaji bulanan / 26.
WORKING_DAYS_DIVISOR = Decimal("26")
NORMAL_DAILY_HOURS = Decimal("8")
OVERTIME_MULTIPLIERS = {"normal": Decimal("1.5"), "rest_day": Decimal("2"), "public_holiday": Decimal("3")}


def money(value):
    return Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def as_decimal(value):
    return Decimal(str(value))


def daily_rate(monthly_salary, divisor=WORKING_DAYS_DIVISOR):
    return money(as_decimal(monthly_salary) / as_decimal(divisor))


def unpaid_leave_amount(monthly_salary, days, divisor=WORKING_DAYS_DIVISOR):
    """Potongan cuti tanpa gaji = kadar sehari x bilangan hari (Akta tidak menetapkan satu formula tunggal)."""
    return money(daily_rate(monthly_salary, divisor) * as_decimal(days))


def overtime_amount(monthly_salary, hours, day_type="normal", daily_hours=NORMAL_DAILY_HOURS):
    """Kadar minimum Akta Kerja 1955: 1.5x (hari biasa), 2x (hari rehat), 3x (cuti umum)."""
    hourly = as_decimal(monthly_salary) / WORKING_DAYS_DIVISOR / as_decimal(daily_hours)
    return money(hourly * OVERTIME_MULTIPLIERS[day_type] * as_decimal(hours))


def employee_age(employee):
    dob = getattr(employee, "date_of_birth", None)
    if not dob:
        return None
    today = date.today()
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


def is_foreign_worker(employee):
    return bool(getattr(employee, "is_foreign_worker", False)) and not getattr(employee, "epf_member_before_1998", False)


def payroll_warnings(employee):
    """Amaran data pekerja yang menjejaskan ketepatan. Papar kepada HR sebelum jana payroll."""
    notes = []
    age = employee_age(employee)
    if age is None:
        notes.append("Tarikh lahir tiada: kategori umur 60 tahun tidak boleh disemak.")
    elif age >= 60:
        notes.append("Pekerja 60 tahun ke atas: kadar EPF belum disokong, sahkan dengan KWSP. SOCSO dan EIS sudah dilaraskan.")
    if is_foreign_worker(employee):
        notes.append("Pekerja asing: sahkan caruman SOCSO dengan PERKESO. EIS tidak dikenakan.")
    return notes


def calculate_payroll(employee, allowance=0, overtime=0, bonus=0, unpaid_leave_deduction=0, pcb=0, other_deduction=0,
                      auto_pcb=False, month=None, ytd=None, claim_reimbursement=0, basic=None):
    """ytd: dict pilihan {gross, epf, pcb, lp}: jumlah terkumpul sebelum bulan ini (untuk PCB automatik).
    claim_reimbursement: bayaran balik claim. Bukan upah: tidak masuk EPF/SOCSO/EIS/PCB, ditambah pada net_pay.
    basic: gaji asas pilihan. Guna nilai rekod payroll lama supaya sejarah tidak berubah bila gaji naik."""
    basic = as_decimal(employee.basic_salary if basic is None else basic)
    allowance = as_decimal(allowance)
    overtime = as_decimal(overtime)
    bonus = as_decimal(bonus)
    unpaid = as_decimal(unpaid_leave_deduction)
    pcb = as_decimal(pcb)
    other = as_decimal(other_deduction)
    claim = as_decimal(claim_reimbursement)

    gross = basic + allowance + overtime + bonus
    wages = max(gross - unpaid, Decimal("0"))
    ordinary = max(basic + allowance + (overtime if EPF_INCLUDE_OVERTIME else Decimal("0")) - unpaid, Decimal("0"))
    epf_wages = wages if EPF_INCLUDE_OVERTIME else max(wages - overtime, Decimal("0"))

    age = employee_age(employee)
    senior = age is not None and age >= 60
    foreign = is_foreign_worker(employee)

    if foreign:
        epf_employer, epf_employee = epf_foreign_contribution(epf_wages)
        socso_employer, socso_employee = socso_contribution(wages, age_60_or_above=FOREIGN_SOCSO_EMPLOYER_ONLY or senior)
        eis_employer, eis_employee = Decimal("0"), Decimal("0")
    else:
        epf_employer, epf_employee = epf_contribution(epf_wages, ordinary_wages=ordinary)
        socso_employer, socso_employee = socso_contribution(wages, age_60_or_above=senior)
        eis_employer, eis_employee = eis_contribution(wages, age_60_or_above=senior)

    if auto_pcb:
        ytd = ytd or {}
        normal_wages = max(epf_wages - bonus, Decimal("0"))
        if foreign:
            normal_epf = epf_foreign_contribution(normal_wages)[1]
        else:
            normal_epf = epf_contribution(normal_wages, ordinary_wages=ordinary)[1]
        pcb = estimate_pcb(
            normal_gross=max(wages - bonus, Decimal("0")), epf_employee=normal_epf, bonus=bonus,
            bonus_epf=max(epf_employee - normal_epf, Decimal("0")),
            category=int(getattr(employee, "tax_category", 1) or 1),
            children=int(getattr(employee, "children_count", 0) or 0),
            month=int(month or date.today().month), ytd_gross=ytd.get("gross", 0), ytd_epf=ytd.get("epf", 0),
            ytd_pcb=ytd.get("pcb", 0), ytd_lp=ytd.get("lp", 0), socso_eis_employee=socso_employee + eis_employee,
            resident=bool(getattr(employee, "is_tax_resident", True)),
        )

    net = gross + claim - unpaid - epf_employee - socso_employee - eis_employee - pcb - other

    return {
        "basic_salary": basic,
        "allowance": allowance,
        "overtime": overtime,
        "bonus": bonus,
        "claim_reimbursement": money(claim),
        "unpaid_leave_deduction": unpaid,
        "epf_employee": money(epf_employee),
        "epf_employer": money(epf_employer),
        "socso_employee": money(socso_employee),
        "socso_employer": money(socso_employer),
        "eis_employee": money(eis_employee),
        "eis_employer": money(eis_employer),
        "pcb": money(pcb),
        "other_deduction": other,
        "net_pay": money(net),
    }


def employer_total_cost(result):
    """Gaji kasar + caruman majikan (EPF, SOCSO, EIS) daripada hasil calculate_payroll."""
    gross = result["basic_salary"] + result["allowance"] + result["overtime"] + result["bonus"]
    return money(gross + result["epf_employer"] + result["socso_employer"] + result["eis_employer"])
