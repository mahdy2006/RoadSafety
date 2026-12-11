"""Simulated thermal camera. Output is synthetic and is labelled 'simulated' everywhere in the UI."""
import math
import random
import time

from .base import ThermalCamera


class SimulatedThermalCamera(ThermalCamera):
    is_simulated = True

    def __init__(self, clock=time.monotonic, vertical_fov_deg=35.0, human_height_m=1.7, period_s=40.0):
        self.clock = clock
        self.vfov = vertical_fov_deg
        self.human_height = human_height_m
        self.period_s = period_s
        self.distance_override = None   # set a number to freeze the simulated person's distance
        self.present = True             # set False for an empty scene
        self._rng = random.Random(42)

    def distance_at(self, t):
        """Person walks back and forth between about 2 m and 11 m."""
        return self.distance_override if self.distance_override is not None else 6.5 + 4.5 * math.sin(2 * math.pi * t / self.period_s)

    def read_frame(self):
        rows, cols, rng = self.rows, self.cols, self._rng
        frame = [[21.0 + 0.3 * r / rows + rng.uniform(-0.3, 0.3) for _ in range(cols)] for r in range(rows)]
        for r in range(14, 20):                       # mildly warm asphalt patch (should be ignored)
            for c in range(20, 30):
                frame[r][c] += 5.5
        for r in range(rows - 5, rows - 2):           # hot engine-like source (should be rejected)
            for c in range(3, 7):
                frame[r][c] = 55.0
        if self.present:
            focal = (rows / 2) / math.tan(math.radians(self.vfov / 2))
            height = min(rows, max(2, round(self.human_height * focal / self.distance_at(self.clock()))))
            width = max(2, round(height * 0.35))
            top = max(0, (rows - height) // 2 + 2)
            col0 = 12 + int(3 * math.sin(self.clock() / 5.0))
            for r in range(top, min(rows, top + height)):
                for c in range(col0, min(cols, col0 + width)):
                    frame[r][c] = 33.5 + rng.uniform(-0.4, 0.4)
        return frame