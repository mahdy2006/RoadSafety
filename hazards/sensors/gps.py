"""Real NMEA GPS receiver on a serial/USB port (requires: pip install pyserial)."""
from core.sensors import SensorError
from hazards.nmea import parse_nmea

from .base import GPSFix, GPSReceiver


class NMEASerialGPS(GPSReceiver):
    def __init__(self, port, baud=9600):
        self.port, self.baud = port, baud
        self._serial = None
        self._lat = self._lon = self._speed = None
        self._sats = None
        self._has_fix = False

    def connect(self):
        try:
            import serial
            self._serial = serial.Serial(self.port, self.baud, timeout=0.1)
        except Exception as exc:
            raise SensorError(f"GPS on {self.port} not available: {exc}") from exc

    def read_fix(self):
        if self._serial is None:
            raise SensorError("GPS is not connected")
        try:
            for _ in range(20):                       # drain whatever has arrived, never block long
                if not self._serial.in_waiting:
                    break
                line = self._serial.readline().decode("ascii", errors="ignore")
                data = parse_nmea(line)
                if not data:
                    continue
                if data["type"] == "GGA":
                    self._has_fix = data["fix_quality"] > 0 and data["lat"] is not None
                    self._sats = data["satellites"]
                    if self._has_fix:
                        self._lat, self._lon = data["lat"], data["lon"]
                elif data["type"] == "RMC":
                    self._speed = data["speed_kmh"]
                    if data["valid"] and data["lat"] is not None:
                        self._lat, self._lon = data["lat"], data["lon"]
                        self._has_fix = True
        except Exception as exc:
            raise SensorError(f"GPS read failed: {exc}") from exc
        if not self._has_fix:
            return None
        return GPSFix(self._lat, self._lon, self._speed, self._sats)

    def close(self):
        if self._serial:
            self._serial.close()
