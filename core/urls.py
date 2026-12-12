from django.urls import path, reverse_lazy
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    path("login/", views.HrmsLoginView.as_view(), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path(
        "lupa-kata-laluan/",
        auth_views.PasswordResetView.as_view(
            template_name="core/password_reset_form.html",
            email_template_name="core/password_reset_email.txt",
            subject_template_name="core/password_reset_subject.txt",
            success_url=reverse_lazy("password_reset_done"),
        ),
        name="password_reset",
    ),
    path(
        "lupa-kata-laluan/hantar/",
        auth_views.PasswordResetDoneView.as_view(
            template_name="core/password_reset_done.html"
        ),
        name="password_reset_done",
    ),
    path(
        "set-semula/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="core/password_reset_confirm.html",
            success_url=reverse_lazy("password_reset_complete"),
        ),
        name="password_reset_confirm",
    ),
    path(
        "set-semula/selesai/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="core/password_reset_complete.html"
        ),
        name="password_reset_complete",
    ),
    path("theme/", views.theme_save, name="theme_save"),
    path("", views.dashboard, name="dashboard"),
    path("employees/", views.employee_list, name="employee_list"),
    path("employees/add/", views.employee_form, name="employee_add"),
    path("employees/<int:pk>/edit/", views.employee_form, name="employee_edit"),
    path("employees/<int:pk>/delete/", views.employee_delete, name="employee_delete"),
    path("departments/", views.department_list, name="department_list"),
    path("departments/add/", views.department_form, name="department_add"),
    path("departments/<int:pk>/edit/", views.department_form, name="department_edit"),
    path("departments/<int:pk>/delete/", views.department_delete, name="department_delete"),
    path("leaves/", views.leave_list, name="leave_list"),
    path("leaves/add/", views.leave_form, name="leave_add"),
    path("leaves/<int:pk>/approve/", views.leave_approve, name="leave_approve"),
    path("leaves/<int:pk>/reject/", views.leave_reject, name="leave_reject"),
    path("attendance/", views.attendance_list, name="attendance_list"),
    path("attendance/check-in/", views.attendance_check_in, name="attendance_check_in"),
    path("attendance/<int:pk>/check-out/", views.attendance_check_out, name="attendance_check_out"),
    path("annual-leave/", views.annual_leave_list, name="annual_leave_list"),
    path("claims/", views.claim_list, name="claim_list"),
    path("claims/add/", views.claim_form, name="claim_add"),
    path("claims/<int:pk>/approve/", views.claim_approve, name="claim_approve"),
    path("claims/<int:pk>/reject/", views.claim_reject, name="claim_reject"),
    path("claims/<int:pk>/paid/", views.claim_mark_paid, name="claim_mark_paid"),
    path("bonuses/", views.bonus_list, name="bonus_list"),
    path("bonuses/add/", views.bonus_form, name="bonus_add"),
    path("bonuses/<int:pk>/approve/", views.bonus_approve, name="bonus_approve"),
    path("bonuses/<int:pk>/reject/", views.bonus_reject, name="bonus_reject"),
    path("bonuses/<int:pk>/paid/", views.bonus_mark_paid, name="bonus_mark_paid"),
    path("payroll/", views.payroll_list, name="payroll_list"),
    path("payroll/generate/", views.payroll_generate, name="payroll_generate"),
    path("payroll/export-bank/", views.payroll_bank_export, name="payroll_bank_export"),
    path("payroll/<int:pk>/edit/", views.payroll_edit, name="payroll_edit"),
    path("payroll/<int:pk>/payslip/", views.payroll_payslip, name="payroll_payslip"),
]
