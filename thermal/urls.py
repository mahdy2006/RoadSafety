from django.urls import path

from . import views

app_name = "thermal"
urlpatterns = [
    path("", views.index, name="index"),
    path("api/state/", views.api_state, name="api_state"),
    path("api/events/", views.api_events, name="api_events"),
]