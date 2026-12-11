"""Glue between sensors, detection logic, alerting and the database."""
import threading
import time

from django.utils import timezone

from core.sensors import SensorError

from .alerts import AlertManager
from .audio import SoundPlayer
from .detection import DetectorConfig, detect
from .models import DetectionEvent

RECONNECT_EVERY_S = 5.0


def detector_config(s):
    return DetectorConfig(
        target_distance_m=s.target_distance_m, min_temp_c=s.min_body_temp_c, max_temp_c=s.max_body_temp_c,
        min_contrast_c=s.min_contrast_c, min_pixels=s.min_blob_pixels, assumed_height_m=s.assumed_object_height_m,
        vertical_fov_deg=s.vertical_fov_deg, min_confidence=s.min_confidence,
    )


class ThermalService:
    def __init__(self, camera, range_sensor=None, player=None, clock=time.monotonic, simulated=False):
        self.camera = camera
        self.range_sensor = range_sensor
        self.player = player or SoundPlayer()
        self.clock = clock
        self.simulated = simulated
        self.alerts = AlertManager()
        self.beep_seq = 0
        self.camera_state = {"state": "connected" if camera else "disabled", "message": ""}
        self._event = None
        self._lock = threading.Lock()
        self._snapshot = {}
        self._last_reconnect = 0.0

    # -- one processing step ---------------------------------------------------
    def process_once(self, cfg):
        now = self.clock()
        self.alerts.configure(cfg.beep_cooldown_s, cfg.lost_frames_to_end, cfg.repeat_beep)
        frame = self._read_frame(now)
        detections = []
        if frame is not None:
            measured = self._read_range()
            detections = [d for d in detect(frame, detector_config(cfg), measured)]
        primary = detections[0] if detections else None

        decision = self.alerts.update(primary is not None, bool(primary and primary.in_range), now)
        if decision.beep:
            self.beep_seq += 1
            if cfg.audio_enabled:
                self.player.beep()
        self._persist(decision, primary)

        with self._lock:
            self._snapshot = {
                "frame": None if frame is None else [[round(t, 1) for t in row] for row in frame],
                "rows": len(frame) if frame else 24,
                "cols": len(frame[0]) if frame else 32,
                "detections": [d.to_dict() for d in detections],
                "alert_active": decision.alert_active,
                "beep_seq": self.beep_seq,
                "browser_beep": cfg.browser_beep,
                "camera": dict(self.camera_state),
                "simulated": self.simulated,
                "target_distance_m": cfg.target_distance_m,
                "updated_at": timezone.now().isoformat(),
            }
        return decision

    def snapshot(self):
        with self._lock:
            if self._snapshot:
                return dict(self._snapshot)
        return {"frame": None, "rows": 24, "cols": 32, "detections": [], "alert_active": False, "beep_seq": 0,
                "browser_beep": True, "camera": dict(self.camera_state), "simulated": self.simulated,
                "target_distance_m": None, "updated_at": None}

    # -- helpers ---------------------------------------------------------------
    def _read_frame(self, now):
        if self.camera is None:
            return None
        try:
            frame = self.camera.read_frame()
            self.camera_state = {"state": "connected", "message": ""}
            return frame
        except SensorError as exc:
            self.camera_state = {"state": "error", "message": str(exc)}
            if now - self._last_reconnect >= RECONNECT_EVERY_S:
                self._last_reconnect = now
                try:
                    self.camera.connect()
                except SensorError:
                    pass
            return None

    def _read_range(self):
        if self.range_sensor is None:
            return None
        try:
            return self.range_sensor.read_distance_m()
        except SensorError:
            return None

    def _persist(self, decision, primary):
        now = timezone.now()
        if primary is not None:
            ev = self._event
            if ev is None:
                ev = DetectionEvent(started_at=now, is_simulated=self.simulated)
            ev.last_seen_at = now
            ev.peak_confidence = max(ev.peak_confidence, primary.confidence)
            ev.mean_temp_c = primary.mean_temp_c
            ev.last_distance_m = primary.distance_m
            ev.min_distance_m = primary.distance_m if ev.min_distance_m is None else min(ev.min_distance_m, primary.distance_m)
            ev.distance_source = primary.distance_source
            ev.entered_range = ev.entered_range or primary.in_range
            if decision.beep:
                ev.alert_count += 1
            ev.save()
            self._event = ev
        if decision.event_ended and self._event is not None:
            self._event.ended_at = now
            self._event.save(update_fields=["ended_at"])
            self._event = None