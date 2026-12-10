from django.urls import path
from . import views

app_name = "leaveplus"

urlpatterns = [
    path("my/", views.my_requests, name="my"),
    path("my/<int:pk>/cancel/", views.cancel, name="cancel"),
    path("my/<int:pk>/file/", views.attachment, name="attachment"),
    path("approvals/", views.approvals, name="approvals"),
    path("approvals/<int:pk>/decide/", views.decide, name="decide"),
    path("carry-forward/", views.carry_forward, name="carry_forward"),
]
