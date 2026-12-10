from django.urls import path
from . import views

app_name = "appraisals"

urlpatterns = [
    path("", views.cycle_list, name="cycle_list"),
    path("cycles/<int:pk>/", views.cycle_detail, name="cycle_detail"),
    path("cycles/<int:pk>/open/", views.cycle_open, name="cycle_open"),
    path("cycles/<int:pk>/close/", views.cycle_close, name="cycle_close"),
    path("criteria/", views.criteria_list, name="criteria_list"),
    path("criteria/<int:pk>/delete/", views.criterion_delete, name="criterion_delete"),
    path("my/", views.my_appraisals, name="my_appraisals"),
    path("team/", views.team_appraisals, name="team_appraisals"),
    path("my/<int:pk>/", views.appraisal_open, name="appraisal_open"),
    path("team/<int:pk>/", views.appraisal_open, name="appraisal_open_team"),
    path("review/<int:pk>/", views.appraisal_open, name="appraisal_review"),
]
