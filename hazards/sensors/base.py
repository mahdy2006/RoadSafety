from abc import abstractmethod
from dataclasses import dataclass

from core.sensors import Sensor


@dataclass
class GPSFix:
    latitude: float
    longitude: float
    speed_kmh: float = None
    satellites: int = None


@dataclass
class IMUSample:
    ax: float
    ay: float
    az: float   # in g


class GPSReceiver(Sensor):
    name = "gps"

    @abstractmethod
    def read_fix(self):
        """Return a GPSFix, or None when there is no valid fix. Raise SensorError on device failure."""


class IMU(Sensor):
    name = "imu"

    @abstractmethod
    def read_sample(self):
        """Return an IMUSample (acceleration in g). Raise SensorError on failure."""


class GroundSensor(Sensor):
    name = "ground"

    @abstractmethod
    def read_distance_m(self):
        """Return distance (m) from a downward-facing sensor to the ground, or None."""
