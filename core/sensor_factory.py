"""Builds the sensor objects for simulation or real-hardware mode.

Real drivers are imported lazily so the project runs on a PC without any hardware libraries.
A sensor that fails to open is reported as an error; the app never silently falls back to
simulated data while in hardware mode.
"""
from django.conf import settings

from hazards.sensors.simulated import SimulatedGPS, SimulatedGroundSensor, SimulatedIMU
from thermal.sensors.simulated import SimulatedThermalCamera


def _status(state, message="", simulated=False):
    return {"state": state, "message": message, "simulated": simulated}


def _open(name, status, factory):
    try:
        sensor = factory()
        sensor.connect()
        status[name] = _status("connected")
        return sensor
    except Exception as exc:  # driver import errors, missing devices, permission errors...
        status[name] = _status("error", str(exc))
        return None


def build_sensors(simulation_mode):
    """Return (sensors dict, status dict). Missing sensors are None."""
    status = {}
    if simulation_mode:
        sensors = {
            "thermal": SimulatedThermalCamera(),
            "range": None,
            "gps": SimulatedGPS(),
            "imu": SimulatedIMU(),
            "ground": SimulatedGroundSensor(),
        }
        for name in ("thermal", "gps", "imu", "ground"):
            status[name] = _status("connected", "Simulated readings", simulated=True)
        status["range"] = _status("disabled", "No range sensor (distance is estimated)", simulated=True)
        return sensors, status

    conf = settings.ROADSENTINEL
    sensors = {"thermal": None, "range": None, "gps": None, "imu": None, "ground": None}

    if conf["THERMAL_SOURCE"] == "mlx90640":
        from thermal.sensors.mlx90640 import MLX90640Camera
        sensors["thermal"] = _open("thermal", status, MLX90640Camera)
    else:
        status["thermal"] = _status("disabled", "Set RS_THERMAL=mlx90640")

    if conf["GPS_PORT"]:
        from hazards.sensors.gps import NMEASerialGPS
        sensors["gps"] = _open("gps", status, lambda: NMEASerialGPS(conf["GPS_PORT"], conf["GPS_BAUD"]))
    else:
        status["gps"] = _status("disabled", "Set RS_GPS_PORT")

    if conf["IMU"] == "mpu6050":
        from hazards.sensors.hardware import MPU6050IMU
        sensors["imu"] = _open("imu", status, lambda: MPU6050IMU(conf["IMU_I2C_BUS"]))
    else:
        status["imu"] = _status("disabled", "Set RS_IMU=mpu6050")

    if conf["GROUND_TRIGGER_PIN"] and conf["GROUND_ECHO_PIN"]:
        from hazards.sensors.hardware import GpioUltrasonic
        sensors["ground"] = _open(
            "ground", status,
            lambda: GpioUltrasonic(int(conf["GROUND_TRIGGER_PIN"]), int(conf["GROUND_ECHO_PIN"]), name="ground"))
    else:
        status["ground"] = _status("disabled", "Set RS_GROUND_TRIGGER and RS_GROUND_ECHO")

    if conf["RANGE_TRIGGER_PIN"] and conf["RANGE_ECHO_PIN"]:
        from hazards.sensors.hardware import GpioUltrasonic
        sensors["range"] = _open(
            "range", status,
            lambda: GpioUltrasonic(int(conf["RANGE_TRIGGER_PIN"]), int(conf["RANGE_ECHO_PIN"]), name="range", max_distance_m=4.0))
    else:
        status["range"] = _status("disabled", "Optional forward ultrasonic sensor not configured")

    return sensors, status