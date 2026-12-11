"""Reads GPS/IMU/ground sensors, runs detectors and stores hazards with their coordinates."""
import time

from core.sensors import SensorError

from .detection import BumpDetector, EdgeDetector, HazardConfig
from .geo import haversine_m
from .models import RoadHazard

FIX_MAX_AGE_S = 3.0


class HazardService:
    def __init__(self, gps, imu, ground, clock=time.monotonic, simulated=False):
        self.gps, self.imu, self.ground = gps, imu, ground
        self.clock = clock
        self.simulated = simulated
        self.bump = BumpDetector()
        self.edge = EdgeDetector()
        self.errors = {}
        self._fix = None
        self._fix_time = None
        self._last = {}   # hazard_type -> (time, lat, lon)

    def process_once(self, cfg):
        now = self.clock()
        hcfg = HazardConfig(cfg.bump_threshold_g, cfg.min_speed_kmh, cfg.edge_drop_m)

        fix = self._read("gps", self.gps and self.gps.read_fix)
        if fix is not None:
            self._fix, self._fix_time = fix, now
        fix = self.current_fix(now)

        recorded = []
        sample = self._read("imu", self.imu and self.imu.read_sample)
        if sample is not None:
            cand = self.bump.update(now, sample.az, fix.speed_kmh if fix else None, hcfg)
            if cand:
                recorded.append(self.record(cand, fix, cfg, now))
        distance = self._read("ground", self.ground and self.ground.read_distance_m)
        cand = self.edge.update(distance, hcfg)
        if cand:
            recorded.append(self.record(cand, fix, cfg, now))
        return [h for h in recorded if h is not None]

    def record(self, cand, fix, cfg, now):
        """Store a candidate unless it duplicates a recent hazard of the same type."""
        last = self._last.get(cand.hazard_type)
        if last:
            t, lat, lon = last
            if now - t < cfg.hazard_cooldown_s:
                return None
            if fix and lat is not None and haversine_m(lat, lon, fix.latitude, fix.longitude) < cfg.hazard_dedupe_m:
                return None
        hazard = RoadHazard.objects.create(
            hazard_type=cand.hazard_type,
            latitude=fix.latitude if fix else None,
            longitude=fix.longitude if fix else None,
            speed_kmh=fix.speed_kmh if fix else None,
            confidence=cand.confidence,
            is_simulated=self.simulated,
            sensor_data=cand.data,
        )
        self._last[cand.hazard_type] = (now, hazard.latitude, hazard.longitude)
        return hazard

    def current_fix(self, now=None):
        now = self.clock() if now is None else now
        if self._fix is not None and now - self._fix_time <= FIX_MAX_AGE_S:
            return self._fix
        return None

    def gps_snapshot(self):
        fix = self.current_fix()
        state = "connected" if self.gps and "gps" not in self.errors else ("error" if self.gps else "disabled")
        return {
            "state": state, "has_fix": fix is not None, "simulated": self.simulated,
            "latitude": fix.latitude if fix else None, "longitude": fix.longitude if fix else None,
            "speed_kmh": None if not fix or fix.speed_kmh is None else round(fix.speed_kmh, 1),
            "satellites": fix.satellites if fix else None,
            "message": self.errors.get("gps", ""),
        }

    def _read(self, name, fn):
        if not fn:
            return None
        try:
            value = fn()
            self.errors.pop(name, None)
            return value
        except SensorError as exc:
            self.errors[name] = str(exc)
            return None
