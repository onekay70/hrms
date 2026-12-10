from django.urls import path
from . import views

app_name = "ess"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("leave/", views.leave_list, name="leave_list"),
    path("claims/", views.claim_list, name="claim_list"),
    path("payslips/", views.payslip_list, name="payslip_list"),
    path("payslips/<int:pk>/", views.payslip_detail, name="payslip_detail"),
    path("bonuses/", views.bonus_list, name="bonus_list"),
    path("profile/", views.profile, name="profile"),
]
