"""Real MLX90640 (32x24) thermal camera over I2C using Adafruit's CircuitPython library.

Requires a Raspberry Pi (or similar) and: pip install adafruit-circuitpython-mlx90640
Test it alone with scripts/test_thermal_camera.py before using it with Django.
"""
from core.sensors import SensorError

from .base import ThermalCamera


class MLX90640Camera(ThermalCamera):
    def __init__(self):
        self._mlx = None

    def connect(self):
        try:
            import adafruit_mlx90640
            import board
            import busio
            i2c = busio.I2C(board.SCL, board.SDA, frequency=800000)
            self._mlx = adafruit_mlx90640.MLX90640(i2c)
            self._mlx.refresh_rate = adafruit_mlx90640.RefreshRate.REFRESH_2_HZ
        except Exception as exc:
            raise SensorError(f"MLX90640 not available: {exc}") from exc

    def read_frame(self):
        if self._mlx is None:
            raise SensorError("MLX90640 is not connected")
        data = [0.0] * (self.rows * self.cols)
        try:
            self._mlx.getFrame(data)  # may raise ValueError after too many retries
        except Exception as exc:
            raise SensorError(f"MLX90640 read failed: {exc}") from exc
        return [data[r * self.cols:(r + 1) * self.cols] for r in range(self.rows)]