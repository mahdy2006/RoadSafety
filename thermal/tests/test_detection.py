import unittest

from thermal.detection import DetectorConfig, detect


def make_frame(rows=24, cols=32, background=22.0, blobs=()):
    frame = [[background] * cols for _ in range(rows)]
    for r0, r1, c0, c1, temp in blobs:
        for r in range(r0, r1 + 1):
            for c in range(c0, c1 + 1):
                frame[r][c] = temp
    return frame


class DetectionTests(unittest.TestCase):
    cfg = DetectorConfig()

    def person(self, height_px):
        top = (24 - height_px) // 2
        return make_frame(blobs=[(top, top + height_px - 1, 14, 14 + max(2, round(height_px * 0.35)) - 1, 33.5)])

    def test_person_like_blob_is_detected(self):
        found = detect(self.person(10), self.cfg)
        self.assertEqual(len(found), 1)
        self.assertGreaterEqual(found[0].confidence, 60)

    def test_empty_and_uniformly_warm_scene_gives_nothing(self):
        self.assertEqual(detect(make_frame(), self.cfg), [])
        self.assertEqual(detect(make_frame(background=34.0), self.cfg), [])

    def test_hot_machinery_is_rejected(self):
        self.assertEqual(detect(make_frame(blobs=[(10, 15, 5, 9, 55.0)]), self.cfg), [])

    def test_low_contrast_is_rejected(self):
        self.assertEqual(detect(make_frame(blobs=[(6, 16, 14, 17, 25.0)]), self.cfg), [])

    def test_too_small_is_rejected(self):
        self.assertEqual(detect(make_frame(blobs=[(10, 11, 10, 10, 33.5)]), self.cfg), [])

    def test_distance_estimate_from_size(self):
        det = detect(self.person(13), self.cfg)[0]     # 1.7 m person, 35 deg vfov, 24 rows
        self.assertAlmostEqual(det.distance_m, 1.7 * 38.05 / 13, delta=0.3)
        self.assertEqual(det.distance_source, "estimated_from_size")

    def test_range_threshold_and_configurable_target(self):
        near = detect(self.person(15), self.cfg)[0]    # about 4.3 m
        far = detect(self.person(6), self.cfg)[0]      # about 10.8 m
        self.assertTrue(near.in_range)
        self.assertFalse(far.in_range)
        wide = DetectorConfig(target_distance_m=12.0)
        self.assertTrue(detect(self.person(6), wide)[0].in_range)
        tight = DetectorConfig(target_distance_m=2.0)
        self.assertFalse(detect(self.person(15), tight)[0].in_range)

    def test_range_sensor_overrides_estimate(self):
        det = detect(self.person(6), self.cfg, measured_distance_m=3.0)[0]
        self.assertEqual(det.distance_source, "range_sensor")
        self.assertTrue(det.in_range)

    def test_blob_filling_frame_height_counts_as_close(self):
        det = detect(make_frame(blobs=[(0, 23, 12, 19, 33.5)]), self.cfg)[0]
        self.assertTrue(det.clipped)
        self.assertTrue(det.in_range)

    def test_closest_detection_is_first(self):
        frame = make_frame(blobs=[(6, 17, 3, 6, 33.5), (2, 20, 20, 26, 33.5)])
        found = detect(frame, self.cfg)
        self.assertEqual(len(found), 2)
        self.assertLessEqual(found[0].distance_m, found[1].distance_m)

    def test_min_confidence_filters(self):
        cool = make_frame(blobs=[(7, 16, 14, 17, 29.0)])      # cooler blob scores lower
        self.assertEqual(len(detect(cool, self.cfg)), 1)
        self.assertEqual(detect(cool, DetectorConfig(min_confidence=95)), [])


if __name__ == "__main__":
    unittest.main()
