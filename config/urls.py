from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("core.urls")),
    path("thermal/", include("thermal.urls")),
    path("hazards/", include("hazards.urls")),
]