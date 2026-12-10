from datetime import date, timedelta
from django.core.management.base import BaseCommand
from core.models import Department, Employee, LeaveRequest, Attendance


class Command(BaseCommand):
    help = "Masukkan data demo"

    def handle(self, *args, **options):
        depts = ["Human Resources", "Finance", "IT", "Operations", "Sales"]
        dept_objs = {}
        for name in depts:
            dept_objs[name], _ = Department.objects.get_or_create(name=name)

        names = [
            ("Ahmad", "Rahman", "IT", "Software Engineer"),
            ("Siti", "Nurhaliza", "Human Resources", "HR Executive"),
            ("Lim", "Wei Jie", "Finance", "Accountant"),
            ("Priya", "Kumar", "Operations", "Operations Manager"),
            ("Daniel", "Tan", "Sales", "Sales Executive"),
            ("Nur", "Aisyah", "Human Resources", "HR Manager"),
        ]
        for i, (first, last, dept, title) in enumerate(names, start=1):
            Employee.objects.get_or_create(
                emp_no=f"EMP{i:03d}",
                defaults=dict(
                    first_name=first, last_name=last, email=f"employee{i}@example.com",
                    phone="0123456789", department=dept_objs[dept], job_title=title,
                    hire_date=date.today() - timedelta(days=365), status="active",
                    basic_salary=4000 + i * 500,
                ),
            )

        emp = Employee.objects.first()
        if emp and not LeaveRequest.objects.exists():
            LeaveRequest.objects.create(
                employee=emp, leave_type="annual",
                start_date=date.today() + timedelta(days=3),
                end_date=date.today() + timedelta(days=5),
                reason="Urusan keluarga.",
            )
        self.stdout.write(self.style.SUCCESS("Data demo berjaya dimasukkan."))
