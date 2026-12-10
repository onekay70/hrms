from django.urls import path
from . import views

app_name = "statutory"

urlpatterns = [
    path("", views.home, name="home"),
    path("company/", views.company_edit, name="company_edit"),
    path("employees/", views.employee_list, name="employee_list"),
    path("employees/fill-defaults/", views.fill_defaults, name="fill_defaults"),
    path("employees/<int:employee_id>/", views.employee_edit, name="employee_edit"),
    path("download/<slug:kind>/", views.download, name="download"),
]
