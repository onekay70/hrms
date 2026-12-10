from django.urls import path
from . import views

app_name = "bulkimport"

urlpatterns = [
    path("", views.index, name="index"),
    path("<slug:target>/guide/", views.guide, name="guide"),
    path("<slug:target>/template/", views.template, name="template"),
    path("<slug:target>/upload/", views.upload, name="upload"),
    path("job/<int:pk>/", views.preview, name="preview"),
    path("job/<int:pk>/run/", views.run, name="run"),
]
