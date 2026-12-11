"""Road hazard detection from accelerometer and downward-ranging data (pure Python, no Django).

Honest limits: an accelerometer only senses that the vehicle was jolted, not what caused it.
A speed bump (up then down) and a pothole (down then up) are separated only by the ORDER of the
vertical acceleration swing, which depends on speed, suspension and sensor mounting. Road edges
cannot be inferred from GPS or acceleration; this module uses a downward-pointing distance
sensor and looks for a sudden increase (a drop-off). Calibrate on your own vehicle.
"""
from collections import deque
from dataclasses import dataclass, field


@dataclass(frozen=True)
class HazardConfig:
    bump_threshold_g: float = 0.35
    min_speed_kmh: float = 5.0
    edge_drop_m: float = 0.25
    window_s: float = 0.6


@dataclass
class HazardCandidate:
    hazard_type: str
    confidence: float          # 0..1 heuristic
    data: dict = field(default_factory=dict)


class BumpDetector:
    """Vertical-acceleration spike analyser. Feed it one sample at a time."""

    def __init__(self, alpha=0.02):
        self.alpha = alpha
        self._baseline = None
        self._window = None  # list of (t, deviation) while an event is being collected

    def update(self, t, az, speed_kmh, cfg):
        if self._baseline is None:
            self._baseline = az
        dev = az - self._baseline
        if self._window is None:
            if abs(dev) >= cfg.bump_threshold_g:
                self._window = [(t, dev)]
            else:
                self._baseline += self.alpha * dev   # only learn gravity/offset from quiet samples
            return None
        self._window.append((t, dev))
        if t - self._window[0][0] < cfg.window_s:
            return None
        samples, self._window = self._window, None
        return self._classify(samples, speed_kmh, cfg)

    @staticmethod
    def _classify(samples, speed_kmh, cfg):
        if speed_kmh is not None and speed_kmh < cfg.min_speed_kmh:
            return None
        thr = cfg.bump_threshold_g
        pos = [(t, d) for t, d in samples if d >= thr]
        neg = [(t, d) for t, d in samples if d <= -thr / 2]
        neg_strong = [(t, d) for t, d in samples if d <= -thr]
        pos_weak = [(t, d) for t, d in samples if d >= thr / 2]
        if pos and neg:
            kind = "speed_bump" if min(t for t, _ in pos) <= min(t for t, _ in neg) else "pothole"
        elif neg_strong and pos_weak:
            kind = "pothole"
        else:
            return None   # one-sided jolt: rough road or noise, not recorded
        peak = max(max(d for _, d in samples), -min(d for _, d in samples))
        confidence = 0.4 + 0.5 * min(1.0, peak / (3 * thr))
        if speed_kmh is None:
            confidence *= 0.8   # speed unknown (no GPS): less certain
        return HazardCandidate(kind, round(min(confidence, 0.95), 2), {"peak_g": round(peak, 2)})


class EdgeDetector:
    """Detects a sudden increase in the distance measured by a downward-facing sensor."""

    def __init__(self, alpha=0.05, confirm_samples=2, history=20):
        self.alpha = alpha
        self.confirm = confirm_samples
        self._baseline = None
        self._over = 0
        self._recent = deque(maxlen=history)

    def update(self, distance_m, cfg):
        if distance_m is None:
            return None
        if self._baseline is None:
            self._baseline = distance_m
        drop = distance_m - self._baseline
        if drop >= cfg.edge_drop_m:
            self._over += 1
            if self._over == self.confirm:
                return HazardCandidate("road_edge", round(min(0.9, 0.5 + drop), 2), {"drop_m": round(drop, 2)})
            return None
        self._over = 0
        self._baseline += self.alpha * (distance_m - self._baseline)
        return None
