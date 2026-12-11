from django.contrib import admin

from .models import RoadHazard


@admin.register(RoadHazard)
class RoadHazardAdmin(admin.ModelAdmin):
    list_display = ("hazard_type", "latitude", "longitude", "confidence", "detected_at", "is_simulated")
    list_filter = ("hazard_type", "is_simulated", "source")
