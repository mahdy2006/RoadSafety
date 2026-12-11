"""Shared base class and error type for every sensor driver."""


class SensorError(Exception):
    """Raised by a driver when hardware is missing, disconnected or returns bad data."""


class Sensor:
    """Minimal lifecycle every driver implements. Hardware code stays inside subclasses."""

    name = "sensor"
    is_simulated = False

    def connect(self):
        """Open the device. Raise SensorError if it cannot be used."""

    def close(self):
        """Release the device."""