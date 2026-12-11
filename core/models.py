from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class SystemSettings(models.Model):
    """Single-row table holding every adjustable option (row id is always 1)."""

    simulation_mode = models.BooleanField(
        default=True, help_text="Use simulated sensors. Turn off only when real hardware is connected."
    )

    # --- Thermal detection ---
    target_distance_m = models.FloatField(
        default=5.0, validators=[MinValueValidator(0.5), MaxValueValidator(30)],
        help_text="Alert when a likely living object is closer than this (metres).",
    )
    min_confidence = models.PositiveSmallIntegerField(
        default=60, validators=[MaxValueValidator(100)],
        help_text="Heuristic score (0-100) a detection must reach to be reported.",
    )
    min_body_temp_c = models.FloatField(default=28.0, help_text="Lowest apparent temperature accepted (deg C).")
    max_body_temp_c = models.FloatField(default=42.0, help_text="Hotter blobs are treated as machinery/heat sources.")
    min_contrast_c = models.FloatField(default=4.0, help_text="Minimum degrees above the scene background.")
    min_blob_pixels = models.PositiveSmallIntegerField(default=4, help_text="Smallest warm blob (in sensor pixels).")
    assumed_object_height_m = models.FloatField(
        default=1.7, validators=[MinValueValidator(0.2), MaxValueValidator(3)],
        help_text="Used only to ESTIMATE distance from blob size (a standing adult).",
    )
    vertical_fov_deg = models.FloatField(
        default=35.0, validators=[MinValueValidator(5), MaxValueValidator(120)],
        help_text="Vertical field of view of the thermal camera. MLX90640 BAA = 35, BAB = 75.",
    )

    # --- Alerts ---
    audio_enabled = models.BooleanField(default=True, help_text="Beep on the computer running Django.")
    browser_beep = models.BooleanField(default=True, help_text="Beep in the browser when an alert starts.")
    beep_cooldown_s = models.FloatField(default=10.0, validators=[MinValueValidator(0)], help_text="Minimum seconds between beeps.")
    repeat_beep = models.BooleanField(default=False, help_text="Repeat reminder beeps while the object stays in range.")
    lost_frames_to_end = models.PositiveSmallIntegerField(default=5, help_text="Frames without a detection that end an event.")

    # --- Road hazards ---
    bump_threshold_g = models.FloatField(default=0.35, validators=[MinValueValidator(0.05)], help_text="Vertical acceleration change (g) that counts as a hit.")
    min_speed_kmh = models.FloatField(default=5.0, validators=[MinValueValidator(0)], help_text="Ignore hits slower than this (when GPS speed is known).")
    edge_drop_m = models.FloatField(default=0.25, validators=[MinValueValidator(0.05)], help_text="Increase in downward distance that counts as a drop-off.")
    hazard_dedupe_m = models.FloatField(default=15.0, validators=[MinValueValidator(0)], help_text="Same hazard type within this distance is not recorded twice.")
    hazard_cooldown_s = models.FloatField(default=5.0, validators=[MinValueValidator(0)], help_text="Minimum seconds between hazards of the same type.")

    class Meta:
        verbose_name_plural = "system settings"

    def __str__(self):
        return "System settings"

    def clean(self):
        if self.min_body_temp_c >= self.max_body_temp_c:
            raise ValidationError("Minimum temperature must be lower than maximum temperature.")

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj