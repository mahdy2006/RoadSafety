from django.test import TestCase

from core.models import SystemSettings
from core.sensors import SensorError
from thermal.models import DetectionEvent
from thermal.sensors.base import ThermalCamera
from thermal.sensors.simulated import SimulatedThermalCamera
from thermal.services import ThermalService


class FakePlayer:
    def __init__(self):
        self.beeps = 0

    def beep(self):
        self.beeps += 1


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


class BrokenCamera(ThermalCamera):
    def read_frame(self):
        raise SensorError("camera unplugged")


class ThermalServiceTests(TestCase):
    def setUp(self):
        self.cfg = SystemSettings.load()
        self.player = FakePlayer()
        self.clock = FakeClock()
        self.cam = SimulatedThermalCamera(clock=self.clock)
        self.service = ThermalService(self.cam, player=self.player, clock=self.clock, simulated=True)

    def run_ticks(self, n):
        for _ in range(n):
            self.clock.t += 0.5
            self.service.process_once(self.cfg)

    def test_event_created_and_beeps_once_in_range(self):
        self.cam.distance_override = 3.0
        self.run_ticks(10)
        self.assertEqual(DetectionEvent.objects.count(), 1)
        ev = DetectionEvent.objects.get()
        self.assertTrue(ev.entered_range and ev.is_simulated)
        self.assertEqual((ev.alert_count, self.player.beeps), (1, 1))

    def test_out_of_range_creates_event_but_no_beep(self):
        self.cam.distance_override = 9.0
        self.run_ticks(6)
        self.assertEqual(self.player.beeps, 0)
        self.assertFalse(DetectionEvent.objects.get().entered_range)

    def test_changing_target_distance_changes_alert(self):
        self.cam.distance_override = 9.0
        self.run_ticks(3)
        self.assertEqual(self.player.beeps, 0)
        self.cfg.target_distance_m = 12.0
        self.run_ticks(2)
        self.assertEqual(self.player.beeps, 1)

    def test_audio_disabled_suppresses_server_beep_but_counts_alert(self):
        self.cfg.audio_enabled = False
        self.cam.distance_override = 3.0
        self.run_ticks(3)
        self.assertEqual(self.player.beeps, 0)
        self.assertEqual(self.service.snapshot()["beep_seq"], 1)

    def test_event_closed_after_object_leaves(self):
        self.cam.distance_override = 3.0
        self.run_ticks(3)
        self.cam.present = False
        self.run_ticks(self.cfg.lost_frames_to_end + 1)
        self.assertIsNotNone(DetectionEvent.objects.get().ended_at)
        self.assertFalse(self.service.snapshot()["alert_active"])

    def test_camera_failure_is_handled(self):
        service = ThermalService(BrokenCamera(), player=self.player, clock=self.clock)
        self.clock.t = 1.0
        service.process_once(self.cfg)
        snap = service.snapshot()
        self.assertEqual(snap["camera"]["state"], "error")
        self.assertIn("unplugged", snap["camera"]["message"])
        self.assertIsNone(snap["frame"])
        self.assertEqual(DetectionEvent.objects.count(), 0)

    def test_missing_camera_is_disabled(self):
        service = ThermalService(None, player=self.player, clock=self.clock)
        service.process_once(self.cfg)
        self.assertEqual(service.snapshot()["camera"]["state"], "disabled")

    def test_snapshot_marks_simulation(self):
        self.run_ticks(1)
        self.assertTrue(self.service.snapshot()["simulated"])
