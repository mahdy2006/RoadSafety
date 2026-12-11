from django import forms

from .models import SystemSettings

GROUPS = [
    ("Simulation", ["simulation_mode"]),
    ("Thermal detection", ["target_distance_m", "min_confidence", "min_body_temp_c", "max_body_temp_c",
                           "min_contrast_c", "min_blob_pixels", "assumed_object_height_m", "vertical_fov_deg"]),
    ("Alerts", ["audio_enabled", "browser_beep", "beep_cooldown_s", "repeat_beep", "lost_frames_to_end"]),
    ("Road hazards", ["bump_threshold_g", "min_speed_kmh", "edge_drop_m", "hazard_dedupe_m", "hazard_cooldown_s"]),
]


class SettingsForm(forms.ModelForm):
    class Meta:
        model = SystemSettings
        fields = "__all__"

    def grouped(self):
        return [(title, [self[name] for name in names]) for title, names in GROUPS]