import unittest

from thermal.alerts import AlertManager


class AlertTests(unittest.TestCase):
    def test_beeps_once_when_entering_range(self):
        am = AlertManager(cooldown_s=10, lost_frames=3)
        first = am.update(True, True, 0)
        self.assertTrue(first.event_started and first.beep and first.alert_active)
        for t in range(1, 30):
            self.assertFalse(am.update(True, True, t).beep)   # same detection: no repeat

    def test_no_beep_outside_range_but_event_tracked(self):
        am = AlertManager()
        d = am.update(True, False, 0)
        self.assertTrue(d.event_started)
        self.assertFalse(d.beep or d.alert_active)

    def test_beep_when_object_later_enters_range(self):
        am = AlertManager(cooldown_s=5)
        am.update(True, False, 0)
        self.assertTrue(am.update(True, True, 1).beep)

    def test_reentry_inside_cooldown_is_suppressed_then_allowed(self):
        am = AlertManager(cooldown_s=10)
        am.update(True, True, 0)
        am.update(True, False, 2)
        self.assertFalse(am.update(True, True, 4).beep)       # flapping: still cooling down
        am.update(True, False, 5)
        self.assertTrue(am.update(True, True, 11).beep)       # cooldown elapsed

    def test_repeat_beep_respects_cooldown(self):
        am = AlertManager(cooldown_s=10, repeat_beep=True)
        beeps = [t for t in range(0, 25) if am.update(True, True, t).beep]
        self.assertEqual(beeps, [0, 10, 20])

    def test_event_ends_after_lost_frames_and_new_event_beeps(self):
        am = AlertManager(cooldown_s=10, lost_frames=3)
        am.update(True, True, 0)
        self.assertFalse(am.update(False, False, 1).event_ended)
        self.assertFalse(am.update(False, False, 2).event_ended)
        self.assertTrue(am.update(False, False, 3).event_ended)
        d = am.update(True, True, 4)
        self.assertTrue(d.event_started and d.beep)

    def test_short_dropout_does_not_split_event(self):
        am = AlertManager(lost_frames=5)
        am.update(True, True, 0)
        am.update(False, False, 1)
        d = am.update(True, True, 2)
        self.assertFalse(d.event_started)
        self.assertFalse(d.beep)


if __name__ == "__main__":
    unittest.main()
