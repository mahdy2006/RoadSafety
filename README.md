# RoadSentinel

A Django road-safety dashboard: it reads a thermal camera, GPS, an IMU and two distance sensors, detects hazards and animals in the vehicle's path, and shows everything live on a web dashboard.

## Pages

- **Dashboard** - live sensor status, active alerts, latest detections and latest road hazards.
- **Thermal** - thermal-camera feed, detection list, sound alerts.
- **Hazards** - hazard map and hazard table with confidence scores.
- **Settings** - sensor and alert configuration.

## Sensors

| Sensor | Bus | Notes |
| --- | --- | --- |
| MLX90640 thermal camera | I2C | frame -> detection pipeline in `thermal/` |
| NMEA GPS | serial | position fix and speed |
| MPU-6050 IMU | I2C | acceleration and orientation |
| HC-SR04 range sensor (x2) | GPIO | distance to obstacles |

Every sensor has a simulated implementation, so the whole app runs with no hardware attached.

## Run it in simulation mode

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install django
python manage.py migrate
python manage.py runserver
```

Then open http://127.0.0.1:8000/.

## Run it with real hardware

Set the `RS_*` environment variables (sensor ports, bus numbers, enable flags) before starting the server. With no `RS_*` variables set, every sensor falls back to its simulated implementation.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | dev placeholder | Django secret key. **Set a real one in production.** |
| `DJANGO_DEBUG` | on | debug mode |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | comma-separated hosts |
| `DB_PASSWORD` | empty | database password |

## Tests

```bash
python manage.py test
```

## Demo

[![RoadSentinel dashboard demo](demo-thumbnail.jpg)](demo.mp4)

Click the image (or [open demo.mp4](demo.mp4) directly) for the 64-second screen recording of the dashboard running on simulated sensors.

