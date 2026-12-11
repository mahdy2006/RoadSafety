from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


class RoadHazard(models.Model):
    """One detected road hazard. Coordinates are nullable because GPS may have no fix."""

    class HazardType(models.TextChoices):
        SPEED_BUMP = "speed_bump", "Speed bump"
        POTHOLE = "pothole", "Pothole"
        ROAD_EDGE = "road_edge", "Road edge"
        OTHER = "other", "Other"

    class Source(models.TextChoices):
        AUTO = "auto", "Automatic"
        MANUAL = "manual", "Manual report"

    hazard_type = models.CharField(max_length=20, choices=HazardType.choices, db_index=True)
    latitude = models.FloatField(null=True, blank=True, validators=[MinValueValidator(-90), MaxValueValidator(90)])
    longitude = models.FloatField(null=True, blank=True, validators=[MinValueValidator(-180), MaxValueValidator(180)])
    speed_kmh = models.FloatField(null=True, blank=True)
    confidence = models.FloatField(default=0, validators=[MinValueValidator(0), MaxValueValidator(1)])
    detected_at = models.DateTimeField(default=timezone.now, db_index=True)
    source = models.CharField(max_length=10, choices=Source.choices, default=Source.AUTO)
    is_simulated = models.BooleanField(default=False)
    sensor_data = models.JSONField(default=dict, blank=True, help_text="Raw values that triggered the detection.")

    class Meta:
        ordering = ["-detected_at"]

    def __str__(self):
        return f"{self.get_hazard_type_display()} at {self.detected_at:%Y-%m-%d %H:%M:%S}"

    @property
    def has_location(self):
        return self.latitude is not None and self.longitude is not None

    def to_dict(self):
        return {
            "id": self.id,
            "type": self.hazard_type,
            "type_label": self.get_hazard_type_display(),
            "latitude": self.latitude,
            "longitude": self.longitude,
            "speed_kmh": None if self.speed_kmh is None else round(self.speed_kmh, 1),
            "confidence": round(self.confidence * 100),
            "detected_at": self.detected_at.isoformat(),
            "source": self.source,
            "is_simulated": self.is_simulated,
        }
