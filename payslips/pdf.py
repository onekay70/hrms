from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.pdfencrypt import StandardEncryption
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from hrcommon.utils import dec


def rm(value):
    return f"{value:,.2f}"


def build_payslip_pdf(payroll, company_name, password=None):
    employee = payroll.employee
    styles = getSampleStyleSheet()
    small = ParagraphStyle("small", parent=styles["Normal"], fontSize=8, textColor=colors.grey)
    buffer = BytesIO()
    encrypt = StandardEncryption(password, canPrint=1, canModify=0, canCopy=0) if password else None
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
                            title=f"Slip Gaji {payroll.month:%m-%Y}", encrypt=encrypt)

    earnings = [("Gaji Asas", dec(payroll, "basic_salary")), ("Elaun", dec(payroll, "allowance")),
                ("Kerja Lebih Masa", dec(payroll, "overtime")), ("Bonus / Insentif", dec(payroll, "bonus")),
                ("Bayaran Balik Claim", dec(payroll, "claim_reimbursement"))]
    deductions = [("KWSP (pekerja)", dec(payroll, "epf_employee")), ("PERKESO (pekerja)", dec(payroll, "socso_employee")),
                  ("EIS (pekerja)", dec(payroll, "eis_employee")), ("PCB", dec(payroll, "pcb")),
                  ("Cuti Tanpa Gaji", dec(payroll, "unpaid_leave_deduction")), ("Potongan Lain", dec(payroll, "other_deduction"))]
    earnings = [r for r in earnings if r[1] or r[0] in ("Gaji Asas",)]
    deductions = [r for r in deductions if r[1]]
    total_earn = sum(v for _, v in earnings)
    total_ded = sum(v for _, v in deductions)
    net = dec(payroll, "net_pay")

    info = Table([
        ["Nama", getattr(employee, "full_name", str(employee)), "No. Pekerja", str(getattr(employee, "emp_no", ""))],
        ["Jawatan", str(getattr(employee, "job_title", "")), "Jabatan", str(getattr(employee, "department", "") or "")],
        ["Bulan", f"{payroll.month:%B %Y}", "", ""],
    ], colWidths=[24 * mm, 62 * mm, 28 * mm, 58 * mm])
    info.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 9), ("TEXTCOLOR", (0, 0), (0, -1), colors.grey),
                              ("TEXTCOLOR", (2, 0), (2, -1), colors.grey), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))

    def block(title, rows, total_label, total):
        data = [[title, "RM"]] + [[n, rm(v)] for n, v in rows] + [[total_label, rm(total)]]
        t = Table(data, colWidths=[110 * mm, 40 * mm])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a8a")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("ALIGN", (1, 0), (1, -1), "RIGHT"), ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"), ("LINEABOVE", (0, -1), (-1, -1), 0.6, colors.black),
            ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, colors.HexColor("#f3f4f6")]),
        ]))
        return t

    employer = [("KWSP (majikan)", dec(payroll, "epf_employer")), ("PERKESO (majikan)", dec(payroll, "socso_employer")),
                ("EIS (majikan)", dec(payroll, "eis_employer"))]
    employer_text = " | ".join(f"{n}: RM {rm(v)}" for n, v in employer)

    net_table = Table([["GAJI BERSIH", f"RM {rm(net)}"]], colWidths=[110 * mm, 40 * mm])
    net_table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#dbeafe")), ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
                                   ("FONTSIZE", (0, 0), (-1, -1), 11), ("ALIGN", (1, 0), (1, 0), "RIGHT")]))

    story = [Paragraph(company_name, styles["Title"]), Paragraph("SLIP GAJI", styles["Heading3"]), info, Spacer(1, 6 * mm),
             block("Pendapatan", earnings, "Jumlah Pendapatan", total_earn), Spacer(1, 4 * mm),
             block("Potongan", deductions or [("Tiada", 0)], "Jumlah Potongan", total_ded), Spacer(1, 4 * mm), net_table,
             Spacer(1, 6 * mm), Paragraph("Caruman majikan (maklumat sahaja): " + employer_text, small), Spacer(1, 4 * mm),
             Paragraph("Dokumen ini dijana oleh komputer dan sulit. Hubungi HR jika terdapat percanggahan.", small)]
    doc.build(story)
    return buffer.getvalue()
