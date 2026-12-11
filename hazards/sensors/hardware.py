"""Real MPU-6050 accelerometer (I2C, smbus2) and HC-SR04 ultrasonic (gpiozero) drivers."""
from core.sensors import SensorError

from .base import GroundSensor, IMU, IMUSample

MPU_ADDR = 0x68
PWR_MGMT_1 = 0x6B
ACCEL_XOUT_H = 0x3B
LSB_PER_G = 16384.0      # default +/-2 g range


def _signed16(hi, lo):
    value = (hi << 8) | lo
    return value - 65536 if value & 0x8000 else value


class MPU6050IMU(IMU):
    def __init__(self, bus=1, address=MPU_ADDR):
        self.bus_id, self.address = bus, address
        self._bus = None

    def connect(self):
        try:
            from smbus2 import SMBus
            self._bus = SMBus(self.bus_id)
            self._bus.write_byte_data(self.address, PWR_MGMT_1, 0)   # wake the chip from sleep
        except Exception as exc:
            raise SensorError(f"MPU-6050 not available: {exc}") from exc

    def read_sample(self):
        if self._bus is None:
            raise SensorError("MPU-6050 is not connected")
        try:
            d = self._bus.read_i2c_block_data(self.address, ACCEL_XOUT_H, 6)
        except Exception as exc:
            raise SensorError(f"MPU-6050 read failed: {exc}") from exc
        return IMUSample(_signed16(d[0], d[1]) / LSB_PER_G, _signed16(d[2], d[3]) / LSB_PER_G,
                         _signed16(d[4], d[5]) / LSB_PER_G)

    def close(self):
        if self._bus:
            self._bus.close()


class GpioUltrasonic(GroundSensor):
    """HC-SR04 on Raspberry Pi GPIO. Used for the downward (ground) sensor and optionally forward range.

    IMPORTANT: the HC-SR04 echo pin outputs 5 V; use a voltage divider before a 3.3 V GPIO pin.
    """

    def __init__(self, trigger_pin, echo_pin, name="ultrasonic", max_distance_m=2.0):
        self.name = name
        self.trigger_pin, self.echo_pin, self.max_distance_m = trigger_pin, echo_pin, max_distance_m
        self._sensor = None

    def connect(self):
        try:
            from gpiozero import DistanceSensor
            self._sensor = DistanceSensor(echo=self.echo_pin, trigger=self.trigger_pin, max_distance=self.max_distance_m)
        except Exception as exc:
            raise SensorError(f"Ultrasonic sensor not available: {exc}") from exc

    def read_distance_m(self):
        if self._sensor is None:
            raise SensorError("Ultrasonic sensor is not connected")
        distance = self._sensor.distance          # gpiozero reports metres, capped at max_distance
        return distance if distance < self.max_distance_m else None

    def close(self):
        if self._sensor:
            self._sensor.close()
