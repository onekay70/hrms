from django.urls import path
from . import views

app_name = "onboarding"

urlpatterns = [
    path("", views.onboarding_list, name="onboarding_list"),
    path("new/", views.onboarding_create, name="onboarding_create"),
    path("<int:pk>/", views.onboarding_detail, name="onboarding_detail"),
    path("tasks/<int:pk>/toggle/", views.task_toggle, name="task_toggle"),
    path("templates/", views.template_list, name="template_list"),
    path("templates/new/", views.template_form, name="template_add"),
    path("templates/<int:pk>/edit/", views.template_form, name="template_edit"),
    path("templates/<int:pk>/", views.template_detail, name="template_detail"),
    path("template-tasks/<int:pk>/delete/", views.template_task_delete, name="template_task_delete"),
    path("my/", views.my_onboarding, name="my_onboarding"),
    path("my/tasks/<int:pk>/complete/", views.my_task_complete, name="my_task_complete"),
]
