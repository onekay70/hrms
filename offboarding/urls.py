from django.urls import path
from . import views

app_name = "offboarding"

urlpatterns = [
    path("", views.offboarding_list, name="offboarding_list"),
    path("new/", views.offboarding_create, name="offboarding_create"),
    path("<int:pk>/", views.offboarding_detail, name="offboarding_detail"),
    path("<int:pk>/cancel/", views.offboarding_cancel, name="offboarding_cancel"),
    path("tasks/<int:pk>/toggle/", views.task_toggle, name="task_toggle"),
    path("templates/", views.template_list, name="template_list"),
    path("templates/<int:pk>/delete/", views.template_delete, name="template_delete"),
    path("my/", views.my_offboarding, name="my_offboarding"),
    path("my/tasks/<int:pk>/complete/", views.my_task_complete, name="my_task_complete"),
]
