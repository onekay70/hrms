from django.urls import path
from . import views

app_name = "documents"

urlpatterns = [
    path("", views.document_list, name="document_list"),
    path("add/", views.document_add, name="document_add"),
    path("<int:pk>/edit/", views.document_edit, name="document_edit"),
    path("<int:pk>/delete/", views.document_delete, name="document_delete"),
    path("<int:pk>/new-version/", views.document_new_version, name="document_new_version"),
    path("<int:pk>/history/", views.document_history, name="document_history"),
    path("<int:pk>/download/", views.document_download, name="document_download"),
    path("<int:pk>/sign/", views.document_sign, name="document_sign"),
    path("versions/<int:pk>/download/", views.version_download, name="version_download"),
    path("expiring/", views.expiring_documents, name="expiring_documents"),
    path("my/", views.my_documents, name="my_documents"),
    path("requirements/", views.requirement_list, name="requirement_list"),
    path("requirements/add/", views.requirement_form, name="requirement_add"),
    path("requirements/<int:pk>/edit/", views.requirement_form, name="requirement_edit"),
    path("requirements/<int:pk>/delete/", views.requirement_delete, name="requirement_delete"),
    path("compliance/", views.compliance_list, name="compliance_list"),
]
