from abc import abstractmethod

from core.sensors import Sensor


class ThermalCamera(Sensor):
    name = "thermal"
    rows = 24
    cols = 32

    @abstractmethod
    def read_frame(self):
        """Return rows x cols list of lists of temperatures in deg C. Raise SensorError on failure."""


class RangeSensor(Sensor):
    name = "range"

    @abstractmethod
    def read_distance_m(self):
        """Return distance in metres, or None when nothing is detected."""