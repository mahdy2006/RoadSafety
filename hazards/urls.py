from django.urls import path

from . import views

app_name = "hazards"
urlpatterns = [
    path("", views.index, name="index"),
    path("api/", views.api_list, name="api_list"),
    path("api/manual/", views.api_manual, name="api_manual"),
]
