from django.urls import path
from . import views

app_name = "rbac"

urlpatterns = [
    path("", views.role_list, name="role_list"),
    path("roles/<int:pk>/", views.role_edit, name="role_edit"),
    path("roles/<int:pk>/delete/", views.role_delete, name="role_delete"),
    path("users/", views.user_assign, name="user_assign"),
]
