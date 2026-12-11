"""Alert/event state machine. Decides WHEN to beep; it never plays sound itself."""
from dataclasses import dataclass


@dataclass
class AlertDecision:
    event_started: bool = False
    event_ended: bool = False
    beep: bool = False
    alert_active: bool = False


class AlertManager:
    """Tracks one detection event at a time and suppresses duplicate beeps.

    * A new event starts at the first detection and ends after `lost_frames` empty frames.
    * A beep is allowed when the object ENTERS the alert range, then never again for the same
      event unless `repeat_beep` is on, and never sooner than `cooldown_s` after the last beep.
    """

    def __init__(self, cooldown_s=10.0, lost_frames=5, repeat_beep=False):
        self.cooldown_s = cooldown_s
        self.lost_frames = lost_frames
        self.repeat_beep = repeat_beep
        self.event_active = False
        self.alert_active = False
        self._missing = 0
        self._last_beep = None

    def configure(self, cooldown_s, lost_frames, repeat_beep):
        self.cooldown_s, self.lost_frames, self.repeat_beep = cooldown_s, lost_frames, repeat_beep

    def update(self, detected, in_range, now):
        decision = AlertDecision()
        if detected:
            self._missing = 0
            if not self.event_active:
                self.event_active = True
                self._last_beep = None
                decision.event_started = True
            entering = in_range and not self.alert_active
            if in_range:
                cooled = self._last_beep is None or now - self._last_beep >= self.cooldown_s
                if cooled and (entering or self.repeat_beep):
                    decision.beep = True
                    self._last_beep = now
            self.alert_active = in_range
        else:
            self.alert_active = False
            if self.event_active:
                self._missing += 1
                if self._missing >= self.lost_frames:
                    self.event_active = False
                    decision.event_ended = True
        decision.alert_active = self.alert_active
        return decision