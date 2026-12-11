from django.db import models
from django.utils import timezone


class DetectionEvent(models.Model):
    """One continuous presence of a likely-living heat signature (not one row per frame)."""

    LIVING_LIKELY = "living_likely"
    LABEL_CHOICES = [(LIVING_LIKELY, "Likely living object")]

    started_at = models.DateTimeField(default=timezone.now, db_index=True)
    last_seen_at = models.DateTimeField(default=timezone.now)
    ended_at = models.DateTimeField(null=True, blank=True)
    label = models.CharField(max_length=20, choices=LABEL_CHOICES, default=LIVING_LIKELY)
    peak_confidence = models.FloatField(default=0)
    mean_temp_c = models.FloatField(null=True, blank=True)
    last_distance_m = models.FloatField(null=True, blank=True)
    min_distance_m = models.FloatField(null=True, blank=True)
    distance_source = models.CharField(max_length=24, blank=True)
    entered_range = models.BooleanField(default=False, help_text="Was ever closer than the target distance.")
    alert_count = models.PositiveIntegerField(default=0)
    is_simulated = models.BooleanField(default=False)

    class Meta:
        ordering = ["-started_at"]

    def __str__(self):
        return f"{self.get_label_display()} at {self.started_at:%Y-%m-%d %H:%M:%S}"

    def to_dict(self):
        return {
            "id": self.id,
            "started_at": self.started_at.isoformat(),
            "ended_at": self.ended_at.isoformat() if self.ended_at else None,
            "label": self.get_label_display(),
            "confidence": round(self.peak_confidence),
            "distance_m": None if self.last_distance_m is None else round(self.last_distance_m, 1),
            "min_distance_m": None if self.min_distance_m is None else round(self.min_distance_m, 1),
            "distance_source": self.distance_source,
            "entered_range": self.entered_range,
            "alert_count": self.alert_count,
            "is_simulated": self.is_simulated,
        }