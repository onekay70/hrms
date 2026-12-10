from django.urls import path
from . import views

app_name = "payslips"

urlpatterns = [
    path("", views.hr_list, name="hr_list"),
    path("send-all/", views.send_all, name="send_all"),
    path("<int:pk>/email/", views.send_one, name="send_one"),
    path("my/", views.my_list, name="my_list"),
    path("my/<int:pk>/pdf/", views.pdf_view, name="pdf"),
]
