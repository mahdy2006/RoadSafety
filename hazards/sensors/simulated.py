"""Simulated GPS, IMU and ground sensor. All readings are synthetic and flagged as simulated."""
import math
import random
import time

from .base import GPSFix, GPSReceiver, GroundSensor, IMU, IMUSample

START_LAT, START_LON = 31.4165, 31.8133    # arbitrary demo start point
SPEED_MS = 8.0                              # about 29 km/h


class SimulatedGPS(GPSReceiver):
    is_simulated = True

    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self._t0 = clock()
        self.fix_available = True

    def read_fix(self):
        if not self.fix_available:
            return None
        d = SPEED_MS * (self.clock() - self._t0)            # metres travelled north-east
        lat = START_LAT + (d * 0.7071) / 111_320.0
        lon = START_LON + (d * 0.7071) / (111_320.0 * math.cos(math.radians(START_LAT)))
        return GPSFix(lat, lon, SPEED_MS * 3.6, 8)


class SimulatedIMU(IMU):
    """Flat road noise, with a speed-bump jolt (up then down) every 20 s and a pothole every 47 s."""
    is_simulated = True

    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self._t0 = clock()
        self._rng = random.Random(7)

    def read_sample(self):
        t = self.clock() - self._t0
        az = 1.0 + self._rng.uniform(-0.03, 0.03)
        if 10.0 <= t % 20.0 < 10.2:
            az += 0.6
        elif 10.2 <= t % 20.0 < 10.4:
            az -= 0.5
        if 25.0 <= t % 47.0 < 25.2:
            az -= 0.6
        elif 25.2 <= t % 47.0 < 25.4:
            az += 0.5
        return IMUSample(0.0, 0.0, az)


class SimulatedGroundSensor(GroundSensor):
    """Constant 0.30 m to the road, with a 0.6 m drop-off every 35 s."""
    is_simulated = True

    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self._t0 = clock()

    def read_distance_m(self):
        t = (self.clock() - self._t0) % 35.0
        return 0.90 if 20.0 <= t < 20.5 else 0.30
