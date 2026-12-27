from dataclasses import dataclass

import cv2
import numpy as np

from racer.core.models import Frame, LaneEstimate


@dataclass(frozen=True)
class VisionConfig:
    # Default: white dashed center line seen in the course clip.
    hsv_ranges: tuple = (((0, 0, 155), (179, 85, 255)),)
    top: float = 0.57
    bottom: float = 0.90
    bands: int = 10
    tolerance: float = 0.035  # fraction of image width
    min_confidence: float = 0.45
    trials: int = 160
    # Signed image-width fractions. Zero follows the detected marking.
    target_offset_top: float = 0.0
    target_offset_bottom: float = 0.0
    # Optional per-frame increase above the road's median saturation.
    adaptive_saturation_margin: int | None = None
    algorithm: str = "bands"
    # dark_dashes only: how much darker than the mat a dash must be (0-255).
    dark_contrast: int = 35
    # dark_dashes only: the mat around the dashes must be at least this bright.
    # Rejects shoes and furniture on a darker floor. 0 turns the check off.
    min_surface: int = 0
    # dark_dashes only: longest dash, in camera heights. White mat dashes are 0.53.
    max_dash: float = 0.90

    def __post_init__(self):
        if not 0 <= self.top < self.bottom < 1 or self.bands < 3:
            raise ValueError("Invalid scan region")
        if not 0 < self.tolerance < 0.5 or not 0 <= self.min_confidence <= 1:
            raise ValueError("Invalid detection thresholds")
        if self.trials < 1 or not self.hsv_ranges:
            raise ValueError("At least one HSV range and trial are required")
        if not (-1 <= self.target_offset_top <= 1 and -1 <= self.target_offset_bottom <= 1):
            raise ValueError("Target offsets must be between -1 and 1")
        if self.adaptive_saturation_margin is not None and not (
            type(self.adaptive_saturation_margin) is int and 0 <= self.adaptive_saturation_margin <= 255
        ):
            raise ValueError("Adaptive saturation margin must be an integer from 0 to 255")
        if self.algorithm not in ("bands", "yellow_divider", "dark_dashes"):
            raise ValueError("Unknown lane detection algorithm")
        if type(self.min_surface) is not int or not 0 <= self.min_surface <= 200:
            raise ValueError("Minimum surface brightness must be 0 to 200")
        if not 0.3 <= self.max_dash <= 2.5:
            raise ValueError("Longest dash must be 0.3 to 2.5 camera heights")
        if type(self.dark_contrast) is not int or not 1 <= self.dark_contrast <= 254:
            raise ValueError("Dark contrast must be an integer from 1 to 254")
        for low, high in self.hsv_ranges:
            if len(low) != 3 or len(high) != 3 or any(
                not 0 <= a <= b <= limit for a, b, limit in zip(low, high, (179, 255, 255))
            ):
                raise ValueError("Invalid HSV range")


class LaneDetector:
    """Fit a center marking to white/yellow pixels in horizontal image bands.

    This is a tunable baseline for tracks with a visible center marking.
    Confidence is a heuristic, not a probability.
    """

    def __init__(self, config: VisionConfig | None = None):
        self.config = config or VisionConfig()
        self._last = None  # frame index and floor path of the last valid lane

    def _target_offset(self, y: float) -> float:
        fraction = (y - self.config.top) / (self.config.bottom - self.config.top)
        fraction = max(0.0, min(1.0, fraction))
        return self.config.target_offset_top + fraction * (
            self.config.target_offset_bottom - self.config.target_offset_top
        )

    def detect(self, frame: Frame) -> LaneEstimate:
        image = frame.image
        if image is None or image.ndim != 3 or image.shape[2] != 3 or min(image.shape[:2]) < 20:
            return LaneEstimate([], 0.0, False)
        if self.config.algorithm == "yellow_divider":
            from racer.vision.yellow_divider import detect_yellow_divider
            return detect_yellow_divider(image, self.config)
        if self.config.algorithm == "dark_dashes":
            from racer.vision.dark_dashes import detect_dark_dashes, to_floor
            previous = None
            if self._last is not None and 0 < frame.index - self._last[0] <= 15:
                previous = self._last[1]
            lane = detect_dark_dashes(image, self.config, previous)
            if lane.valid:
                self._last = frame.index, to_floor(lane.centerline, image.shape[1], image.shape[0])
            return lane
        height, width = image.shape[:2]
        # Work at a fixed width so thresholds behave similarly at different resolutions.
        small = cv2.resize(image, (640, max(20, round(height * 640 / width))))
        h, w = small.shape[:2]
        hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
        saturation_floor = 0
        if self.config.adaptive_saturation_margin is not None:
            roi = hsv[int(self.config.top * h):int(self.config.bottom * h), w // 4:3 * w // 4, 1]
            if roi.size:
                saturation_floor = round(float(np.median(roi)) + self.config.adaptive_saturation_margin)
        mask = np.zeros((h, w), np.uint8)
        for low, high in self.config.hsv_ranges:
            adjusted_low = (low[0], max(low[1], saturation_floor), low[2])
            if adjusted_low[1] > high[1]:
                continue
            mask |= cv2.inRange(hsv, np.array(adjusted_low, np.uint8), np.array(high, np.uint8))
        # Each band may contain a center dash and several competing markings.
        candidates = []
        edges = np.linspace(self.config.bottom * h, self.config.top * h, self.config.bands + 1).astype(int)
        for band, (bottom, top) in enumerate(zip(edges, edges[1:])):
            if bottom <= top:
                continue
            occupied = (mask[top:bottom].max(axis=0) > 0).astype(np.int8)
            changes = np.diff(np.pad(occupied, (1, 1)))
            starts = np.flatnonzero(changes == 1)
            ends = np.flatnonzero(changes == -1)
            y = (top + bottom) / (2 * h)
            for left, right in zip(starts, ends):
                if 5 <= right - left <= 0.09 * w:
                    candidates.append(((left + right - 1) / (2 * w), y, band))
        if len(candidates) < 3:
            return LaneEstimate([], 0.0, False)
        data = np.asarray(candidates, dtype=float)
        xs, ys, bands = data.T
        if len(np.unique(bands)) < 3:
            return LaneEstimate([], 0.0, False)
        rng = np.random.default_rng(42)
        best_score = -float("inf")
        best = None
        best_inliers = None
        # Fit x as a quadratic in y. Score one match per band to avoid
        # rewarding noisy bands with many white markings.
        for _ in range(self.config.trials):
            ids = rng.choice(len(xs), 3, replace=False)
            if len(set(bands[ids])) < 3 or np.ptp(ys[ids]) < 0.12:
                continue
            try:
                coef = np.linalg.solve(np.vander(ys[ids], 3), xs[ids])
            except np.linalg.LinAlgError:
                continue
            predicted = np.polyval(coef, ys)
            errors = np.abs(predicted - xs)
            nearest = []
            for band in np.unique(bands):
                group = np.flatnonzero(bands == band)
                idx = group[np.argmin(errors[group])]
                if errors[idx] <= self.config.tolerance:
                    nearest.append(idx)
            if len(nearest) < 3:
                continue
            bottom_x = float(np.polyval(coef, self.config.bottom))
            top_x = float(np.polyval(coef, self.config.top))
            if not -0.25 <= bottom_x <= 1.25 or not -0.5 <= top_x <= 1.5:
                continue
            residual = float(errors[nearest].mean())
            # Prefer a smooth marking near the camera's forward direction.
            slope_at_bottom = 2 * coef[0] * self.config.bottom + coef[1]
            target_bottom_x = bottom_x + self._target_offset(self.config.bottom)
            score = len(nearest) - residual / self.config.tolerance - 7 * abs(target_bottom_x - 0.5)
            score -= 0.8 * abs(coef[0]) + 0.5 * abs(slope_at_bottom)
            if score > best_score:
                best_score, best, best_inliers = score, coef, nearest
        if best is None or best_inliers is None:
            return LaneEstimate([], 0.0, False)
        ids = np.asarray(best_inliers)
        coef = np.polyfit(ys[ids], xs[ids], 2)
        residual = float(np.abs(np.polyval(coef, ys[ids]) - xs[ids]).mean())
        confidence = len(ids) / self.config.bands
        confidence *= max(0.0, 1 - residual / self.config.tolerance)
        near, far = float(ys[ids].max()), float(ys[ids].min())
        points = []
        for y in np.linspace(near, far, 8):
            x = float(np.polyval(coef, y)) + self._target_offset(float(y))
            if 0 <= x < 1:
                points.append((x * width, y * height))
        return LaneEstimate(points, float(confidence), len(points) >= 2 and confidence >= self.config.min_confidence)
