import json

from django.test import TestCase, override_settings
from django.urls import reverse

from core.models import SystemSettings
from core.sensors import SensorError
from hazards.detection import HazardCandidate
from hazards.models import RoadHazard
from hazards.sensors.base import GPSFix, GPSReceiver, IMU
from hazards.services import HazardService


class FixedGPS(GPSReceiver):
    def __init__(self, fix):
        self.fix = fix

    def read_fix(self):
        return self.fix


class BrokenGPS(GPSReceiver):
    def read_fix(self):
        raise SensorError("serial port closed")


class Clock:
    t = 100.0

    def __call__(self):
        return self.t


class HazardServiceTests(TestCase):
    def setUp(self):
        self.cfg = SystemSettings.load()
        self.clock = Clock()

    def service(self, gps):
        return HazardService(gps, None, None, clock=self.clock, simulated=True)

    def test_coordinates_stored_with_hazard(self):
        svc = self.service(FixedGPS(GPSFix(30.0444, 31.2357, 25.0, 7)))
        svc.process_once(self.cfg)
        h = svc.record(HazardCandidate("speed_bump", 0.8, {"peak_g": 0.7}), svc.current_fix(), self.cfg, self.clock())
        h.refresh_from_db()
        self.assertEqual((h.latitude, h.longitude, h.speed_kmh), (30.0444, 31.2357, 25.0))
        self.assertTrue(h.is_simulated)
        self.assertEqual(h.sensor_data["peak_g"], 0.7)

    def test_hazard_without_gps_has_null_coordinates(self):
        svc = self.service(FixedGPS(None))
        h = svc.record(HazardCandidate("pothole", 0.6), svc.current_fix(), self.cfg, self.clock())
        self.assertIsNone(h.latitude)
        self.assertFalse(h.has_location)

    def test_duplicate_suppressed_by_cooldown_then_distance(self):
        svc = self.service(FixedGPS(GPSFix(30.0, 31.0, 20.0)))
        svc.process_once(self.cfg)
        cand = HazardCandidate("speed_bump", 0.8)
        self.assertIsNotNone(svc.record(cand, svc.current_fix(), self.cfg, 100.0))
        self.assertIsNone(svc.record(cand, svc.current_fix(), self.cfg, 102.0))     # cooldown
        self.assertIsNone(svc.record(cand, svc.current_fix(), self.cfg, 200.0))     # same place
        far = GPSFix(30.01, 31.0, 20.0)
        self.assertIsNotNone(svc.record(cand, far, self.cfg, 300.0))
        self.assertEqual(RoadHazard.objects.count(), 2)

    def test_gps_failure_is_reported_not_raised(self):
        svc = self.service(BrokenGPS())
        svc.process_once(self.cfg)
        self.assertIn("serial port closed", svc.errors["gps"])
        self.assertEqual(svc.gps_snapshot()["state"], "error")
        self.assertFalse(svc.gps_snapshot()["has_fix"])

    def test_stale_fix_expires(self):
        svc = self.service(FixedGPS(GPSFix(30.0, 31.0)))
        svc.process_once(self.cfg)
        self.assertIsNotNone(svc.current_fix())
        self.clock.t += 10
        svc._fix_time = 100.0
        self.assertIsNone(svc.current_fix())

    def test_full_pipeline_records_speed_bump(self):
        class BumpIMU(IMU):
            def __init__(self):
                self.devs = [0.0] * 30 + [0.6] * 4 + [-0.5] * 4 + [0.0] * 20
                self.i = 0

            def read_sample(self):
                from hazards.sensors.base import IMUSample
                v = self.devs[self.i]
                self.i += 1
                return IMUSample(0, 0, 1.0 + v)

        imu = BumpIMU()
        svc = HazardService(FixedGPS(GPSFix(30.0, 31.0, 30.0)), imu, None, clock=self.clock, simulated=True)
        for _ in range(len(imu.devs)):
            self.clock.t += 0.05
            svc.process_once(self.cfg)
        h = RoadHazard.objects.get()
        self.assertEqual(h.hazard_type, "speed_bump")
        self.assertEqual(h.latitude, 30.0)


@override_settings(ROADSENTINEL={"AUTO_START": False})
class HazardApiTests(TestCase):
    def setUp(self):
        RoadHazard.objects.create(hazard_type="speed_bump", latitude=30.1, longitude=31.2, confidence=0.9)
        RoadHazard.objects.create(hazard_type="pothole", latitude=30.2, longitude=31.3, confidence=0.7)
        RoadHazard.objects.create(hazard_type="road_edge", confidence=0.5)

    def test_list_and_filter(self):
        data = self.client.get(reverse("hazards:api_list")).json()
        self.assertEqual(len(data["results"]), 3)
        self.assertEqual(data["counts"]["pothole"], 1)
        only = self.client.get(reverse("hazards:api_list"), {"type": "pothole"}).json()
        self.assertEqual([h["type"] for h in only["results"]], ["pothole"])

    def test_unknown_filter_is_rejected(self):
        self.assertEqual(self.client.get(reverse("hazards:api_list"), {"type": "nope"}).status_code, 400)

    def test_manual_report_stores_coordinates(self):
        body = {"hazard_type": "pothole", "latitude": 31.41, "longitude": 31.81}
        resp = self.client.post(reverse("hazards:api_manual"), json.dumps(body), content_type="application/json")
        self.assertEqual(resp.status_code, 201)
        h = RoadHazard.objects.get(source="manual")
        self.assertEqual((h.latitude, h.longitude, h.confidence), (31.41, 31.81, 1.0))

    def test_manual_report_validation(self):
        url = reverse("hazards:api_manual")
        post = lambda b: self.client.post(url, json.dumps(b), content_type="application/json")
        self.assertEqual(post({"hazard_type": "bogus", "latitude": 1, "longitude": 1}).status_code, 400)
        self.assertEqual(post({"hazard_type": "pothole", "latitude": 99, "longitude": 1}).status_code, 400)
        self.assertEqual(post({"hazard_type": "pothole", "latitude": "abc", "longitude": 1}).status_code, 400)
        self.assertEqual(self.client.post(url, "{bad", content_type="application/json").status_code, 400)

    def test_manual_report_without_coordinates_or_gps_fails(self):
        resp = self.client.post(reverse("hazards:api_manual"), json.dumps({"hazard_type": "pothole"}), content_type="application/json")
        self.assertEqual(resp.status_code, 400)

    def test_get_not_allowed_on_manual(self):
        self.assertEqual(self.client.get(reverse("hazards:api_manual")).status_code, 405)
