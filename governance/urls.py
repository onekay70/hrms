from django.urls import path
from . import views

app_name = "governance"

urlpatterns = [
    path("managers/", views.manager_assignments, name="manager_assignments"),
    path("audit/", views.audit_list, name="audit_list"),
]
