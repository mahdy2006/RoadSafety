from django.test import TestCase, override_settings
from django.urls import reverse

from core.forms import SettingsForm
from core.models import SystemSettings


class SettingsModelTests(TestCase):
    def test_defaults_and_singleton(self):
        s = SystemSettings.load()
        self.assertTrue(s.simulation_mode)
        self.assertEqual(s.target_distance_m, 5.0)
        SystemSettings().save()
        self.assertEqual(SystemSettings.objects.count(), 1)

    def test_temperature_window_validation(self):
        s = SystemSettings.load()
        s.min_body_temp_c, s.max_body_temp_c = 40, 30
        with self.assertRaises(Exception):
            s.full_clean()


@override_settings(ROADSENTINEL={"AUTO_START": False})
class ViewTests(TestCase):
    def test_pages_render(self):
        for name in ("core:dashboard", "core:settings", "thermal:index", "hazards:index"):
            resp = self.client.get(reverse(name))
            self.assertEqual(resp.status_code, 200, name)
        self.assertContains(self.client.get(reverse("core:dashboard")), "SIMULATION MODE")

    def test_settings_post_updates_target_distance(self):
        data = {f: getattr(SystemSettings.load(), f) for f in SettingsForm().fields}
        data = {k: v for k, v in data.items() if v is not False}   # unchecked boxes are simply not posted
        data["target_distance_m"] = 7.5
        resp = self.client.post(reverse("core:settings"), data)
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(SystemSettings.load().target_distance_m, 7.5)

    def test_settings_rejects_bad_temperature_window(self):
        data = {f: getattr(SystemSettings.load(), f) for f in SettingsForm().fields}
        data = {k: v for k, v in data.items() if v is not False}
        data.update(min_body_temp_c=45, max_body_temp_c=30)
        resp = self.client.post(reverse("core:settings"), data)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(SystemSettings.load().min_body_temp_c, 28.0)

    def test_status_api_without_sensor_thread(self):
        data = self.client.get(reverse("core:api_status")).json()
        self.assertEqual(data["mode"], "simulation")
        self.assertFalse(data["started"])
        self.assertEqual(data["hazard_count"], 0)
