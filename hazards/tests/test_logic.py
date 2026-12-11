import random
import unittest

from hazards.detection import BumpDetector, EdgeDetector, HazardConfig
from hazards.geo import haversine_m
from hazards.nmea import parse_nmea, verify_checksum

CFG = HazardConfig()
GGA = "$GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M,46.9,M,,*47"
RMC = "$GPRMC,123519,A,4807.038,N,01131.000,E,022.4,084.4,230394,003.1,W*6A"


def feed(det, devs, speed=30.0, hz=20):
    """Feed vertical-acceleration deviations (g) at hz samples/s; return the hazards found."""
    out = []
    rng = random.Random(1)
    for i, dev in enumerate(devs):
        res = det.update(i / hz, 1.0 + dev + rng.uniform(-0.02, 0.02), speed, CFG)
        if res:
            out.append(res)
    return out


QUIET = [0.0] * 40
BUMP = [0.6] * 4 + [-0.5] * 4 + [0.0] * 20
POTHOLE = [-0.6] * 4 + [0.5] * 4 + [0.0] * 20


class BumpTests(unittest.TestCase):
    def test_speed_bump_pattern(self):
        res = feed(BumpDetector(), QUIET + BUMP + QUIET)
        self.assertEqual([r.hazard_type for r in res], ["speed_bump"])
        self.assertTrue(0.4 <= res[0].confidence <= 0.95)

    def test_pothole_pattern(self):
        res = feed(BumpDetector(), QUIET + POTHOLE + QUIET)
        self.assertEqual([r.hazard_type for r in res], ["pothole"])

    def test_noise_and_small_vibration_ignored(self):
        self.assertEqual(feed(BumpDetector(), [0.1, -0.1] * 50), [])

    def test_one_sided_jolt_ignored(self):
        self.assertEqual(feed(BumpDetector(), QUIET + [0.7] * 3 + [0.0] * 30), [])

    def test_slow_vehicle_ignored(self):
        self.assertEqual(feed(BumpDetector(), QUIET + BUMP + QUIET, speed=1.0), [])

    def test_unknown_speed_allowed_with_lower_confidence(self):
        known = feed(BumpDetector(), QUIET + BUMP + QUIET, speed=30.0)[0]
        unknown = feed(BumpDetector(), QUIET + BUMP + QUIET, speed=None)[0]
        self.assertLess(unknown.confidence, known.confidence)

    def test_threshold_is_configurable(self):
        high = HazardConfig(bump_threshold_g=0.9)
        det = BumpDetector()
        res = [det.update(i / 20, 1.0 + d, 30.0, high) for i, d in enumerate(QUIET + BUMP + QUIET)]
        self.assertFalse(any(res))


class EdgeTests(unittest.TestCase):
    def test_drop_off_detected_once(self):
        det = EdgeDetector()
        readings = [0.30] * 20 + [0.9] * 10 + [0.30] * 10
        found = [r for r in (det.update(d, CFG) for d in readings) if r]
        self.assertEqual([f.hazard_type for f in found], ["road_edge"])

    def test_flat_ground_and_missing_readings(self):
        det = EdgeDetector()
        self.assertEqual([det.update(d, CFG) for d in [0.3, 0.31, None, 0.29]], [None] * 4)


class NmeaAndGeoTests(unittest.TestCase):
    def test_checksum(self):
        self.assertTrue(verify_checksum(GGA))
        self.assertFalse(verify_checksum(GGA.replace("4807", "4808")))

    def test_gga(self):
        d = parse_nmea(GGA)
        self.assertEqual((d["type"], d["fix_quality"], d["satellites"]), ("GGA", 1, 8))
        self.assertAlmostEqual(d["lat"], 48.1173, places=4)
        self.assertAlmostEqual(d["lon"], 11.5167, places=4)

    def test_rmc_speed_knots_to_kmh(self):
        d = parse_nmea(RMC)
        self.assertTrue(d["valid"])
        self.assertAlmostEqual(d["speed_kmh"], 22.4 * 1.852, places=2)

    def test_garbage_returns_none(self):
        self.assertIsNone(parse_nmea("not nmea"))
        self.assertIsNone(parse_nmea(""))

    def test_haversine(self):
        self.assertAlmostEqual(haversine_m(30.0, 31.0, 30.0, 31.0), 0.0)
        self.assertAlmostEqual(haversine_m(0, 0, 0, 1), 111195, delta=200)


if __name__ == "__main__":
    unittest.main()
