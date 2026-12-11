"""Background sensor loop shared by the whole Django process.

One daemon thread ticks every 50 ms (hazard sensors) and every 500 ms (thermal camera).
Views only read snapshots; they never touch hardware directly.
"""
import logging
import threading
import time

from django.conf import settings
from django.db import close_old_connections

logger = logging.getLogger(__name__)


class Runtime:
    SETTINGS_REFRESH_S = 2.0
    THERMAL_INTERVAL_S = 0.5
    TICK_S = 0.05

    def __init__(self):
        self._lock = threading.Lock()
        self._thread = None
        self._stop = threading.Event()
        self.thermal = None
        self.hazards = None
        self.sensor_status = {}
        self.cfg = None
        self._cfg_loaded = 0.0
        self._sim = None

    # -- lifecycle -----------------------------------------------------------
    def ensure_started(self):
        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            self._refresh(force=True)
            self._stop.clear()
            self._thread = threading.Thread(target=self._loop, name="roadsentinel-sensors", daemon=True)
            self._thread.start()

    def stop(self):
        self._stop.set()

    def invalidate(self):
        """Force settings to be re-read on the next tick (called after the Settings page saves)."""
        self._cfg_loaded = 0.0

    # -- internals -----------------------------------------------------------
    def _refresh(self, force=False):
        now = time.monotonic()
        if not force and now - self._cfg_loaded < self.SETTINGS_REFRESH_S:
            return
        from core.models import SystemSettings
        cfg = SystemSettings.load()
        self._cfg_loaded = now
        if self._sim is None or cfg.simulation_mode != self._sim:
            self._rebuild(cfg.simulation_mode)
        self.cfg = cfg

    def _rebuild(self, simulation_mode):
        from core.sensor_factory import build_sensors
        from hazards.services import HazardService
        from thermal.services import ThermalService

        for sensor in (self.thermal and self.thermal.camera, self.hazards and self.hazards.gps,
                       self.hazards and self.hazards.imu, self.hazards and self.hazards.ground):
            try:
                sensor and sensor.close()
            except Exception:
                logger.exception("Error closing sensor")
        sensors, status = build_sensors(simulation_mode)
        self.thermal = ThermalService(sensors["thermal"], sensors["range"], simulated=simulation_mode)
        self.hazards = HazardService(sensors["gps"], sensors["imu"], sensors["ground"], simulated=simulation_mode)
        self.sensor_status = status
        self._sim = simulation_mode
        logger.info("Sensors built (%s mode)", "simulation" if simulation_mode else "hardware")

    def _loop(self):
        next_thermal = 0.0
        while not self._stop.is_set():
            try:
                self._refresh()
                now = time.monotonic()
                self.hazards.process_once(self.cfg)
                if now >= next_thermal:
                    self.thermal.process_once(self.cfg)
                    next_thermal = now + self.THERMAL_INTERVAL_S
            except Exception:
                logger.exception("Sensor loop error")
            finally:
                close_old_connections()
            self._stop.wait(self.TICK_S)

    # -- read side -----------------------------------------------------------
    def snapshot(self):
        if self.thermal is None:
            return {"started": False, "sensors": {}, "thermal": None, "gps": None}
        return {
            "started": True,
            "sensors": self.sensor_status,
            "thermal": self.thermal.snapshot(),
            "gps": self.hazards.gps_snapshot(),
            "hazard_errors": self.hazards.errors,
        }


_runtime = Runtime()


def get_runtime():
    """Return the shared Runtime, starting it if AUTO_START is enabled."""
    if settings.ROADSENTINEL["AUTO_START"]:
        _runtime.ensure_started()
    return _runtime