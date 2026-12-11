"""Living-object detection on a low-resolution thermal frame (pure Python, no Django).

This is a HEURISTIC, not a classifier. It uses several cues instead of a single temperature
threshold: warmth relative to the scene background, an absolute apparent-temperature window
(rejects hot machinery), blob size, fill ratio and aspect ratio. Apparent temperature at
range is much lower than skin temperature because a person covers only a few sensor pixels.
It cannot tell a person from an animal or from a warm object of similar size and shape.
"""
import math
from dataclasses import asdict, dataclass
from statistics import median


@dataclass(frozen=True)
class DetectorConfig:
    target_distance_m: float = 5.0
    min_temp_c: float = 28.0
    max_temp_c: float = 42.0
    min_contrast_c: float = 4.0
    min_pixels: int = 4
    assumed_height_m: float = 1.7
    vertical_fov_deg: float = 35.0
    min_confidence: int = 60


@dataclass
class Detection:
    bbox: tuple              # (row_min, col_min, row_max, col_max), inclusive
    pixels: int
    mean_temp_c: float
    contrast_c: float
    confidence: float        # heuristic 0-100 score, NOT a probability
    distance_m: float
    distance_source: str     # "range_sensor" or "estimated_from_size"
    clipped: bool            # touches top/bottom edge: object larger than the field of view
    in_range: bool

    def to_dict(self):
        data = asdict(self)
        data["bbox"] = list(self.bbox)
        data["mean_temp_c"] = round(self.mean_temp_c, 1)
        data["contrast_c"] = round(self.contrast_c, 1)
        data["confidence"] = round(self.confidence)
        data["distance_m"] = None if self.distance_m is None else round(self.distance_m, 1)
        return data


def find_components(mask):
    """8-connected components of a boolean grid. Returns a list of [(row, col), ...]."""
    rows = len(mask)
    cols = len(mask[0]) if rows else 0
    seen = [[False] * cols for _ in range(rows)]
    components = []
    for r in range(rows):
        for c in range(cols):
            if not mask[r][c] or seen[r][c]:
                continue
            stack, comp = [(r, c)], []
            seen[r][c] = True
            while stack:
                cr, cc = stack.pop()
                comp.append((cr, cc))
                for dr in (-1, 0, 1):
                    for dc in (-1, 0, 1):
                        nr, nc = cr + dr, cc + dc
                        if 0 <= nr < rows and 0 <= nc < cols and mask[nr][nc] and not seen[nr][nc]:
                            seen[nr][nc] = True
                            stack.append((nr, nc))
            components.append(comp)
    return components


def _score_temp(mean):
    if 30.0 <= mean <= 37.0:
        return 1.0
    outside = 30.0 - mean if mean < 30.0 else mean - 37.0
    return max(0.0, 1.0 - outside / 6.0)


def detect(frame, cfg, measured_distance_m=None):
    """Return detections (closest first) that pass every filter in `cfg`."""
    rows = len(frame)
    cols = len(frame[0]) if rows else 0
    if not rows or not cols:
        return []

    background = median(t for row in frame for t in row)
    warm = [[frame[r][c] - background >= cfg.min_contrast_c for c in range(cols)] for r in range(rows)]
    focal_px = (rows / 2) / math.tan(math.radians(cfg.vertical_fov_deg / 2))

    results = []
    for comp in find_components(warm):
        n = len(comp)
        if n < cfg.min_pixels:
            continue
        temps = [frame[r][c] for r, c in comp]
        if max(temps) > cfg.max_temp_c:      # machinery / hot surface
            continue
        mean = sum(temps) / n
        if mean < cfg.min_temp_c:
            continue

        r0 = min(r for r, _ in comp)
        r1 = max(r for r, _ in comp)
        c0 = min(c for _, c in comp)
        c1 = max(c for _, c in comp)
        h, w = r1 - r0 + 1, c1 - c0 + 1
        aspect, fill = h / w, n / (h * w)
        if fill < 0.35 or not (0.3 <= aspect <= 6.0):
            continue

        contrast = mean - background
        score = (0.30 * _score_temp(mean)
                 + 0.25 * min(1.0, contrast / 10.0)
                 + 0.20 * (1.0 if 0.8 <= aspect <= 4.0 else 0.5)
                 + 0.15 * min(1.0, fill / 0.7)
                 + 0.10 * min(1.0, n / 12.0))
        confidence = 100.0 * score
        if confidence < cfg.min_confidence:
            continue

        clipped = r0 == 0 or r1 == rows - 1
        if measured_distance_m is not None:
            distance, source, in_range = measured_distance_m, "range_sensor", measured_distance_m <= cfg.target_distance_m
        else:
            distance, source = cfg.assumed_height_m * focal_px / h, "estimated_from_size"
            # A blob cut off by the frame edge means the object is larger than the view: close.
            in_range = clipped or distance <= cfg.target_distance_m
        results.append(Detection((r0, c0, r1, c1), n, mean, contrast, confidence, distance, source, clipped, in_range))

    results.sort(key=lambda d: (d.distance_m, -d.confidence))
    return results