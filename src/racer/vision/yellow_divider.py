"""Local-contrast divider fitting for the low-resolution simulator camera."""
import cv2
import numpy as np

from racer.core.models import LaneEstimate


def detect_yellow_divider(image, config):
    original_h, original_w = image.shape[:2]
    if original_w < 40:
        return LaneEstimate([], 0.0, False)
    if original_w > 320:
        image = cv2.resize(image, (320, max(20, round(original_h * 320 / original_w))))
    h, w = image.shape[:2]
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    b, g, r = cv2.split(image.astype(np.float32))
    yellow = np.minimum(r, g) - b
    radius = max(5, round(w * 0.0625))
    padded = np.pad(yellow, ((0, 0), (radius, radius)), mode="edge")
    windows = np.lib.stride_tricks.sliding_window_view(padded, 2 * radius + 1, axis=1)
    contrast = yellow - np.median(windows, axis=-1)
    mask = np.zeros((h, w), dtype=bool)
    for low, high in config.hsv_ranges:
        # Local contrast separates the marking from similarly colored pavement.
        mask |= ((hsv[:, :, 0] >= low[0]) & (hsv[:, :, 0] <= high[0])
                 & (hsv[:, :, 1] >= max(0, low[1] - 15)) & (hsv[:, :, 1] <= high[1])
                 & (hsv[:, :, 2] >= max(0, low[2] - 40)) & (hsv[:, :, 2] <= high[2]))
    mask &= contrast >= 10
    rows = np.arange(round(config.top * h), round(config.bottom * h), max(1, round(h / 60)))
    peaks = []
    for row_index, y in enumerate(rows):
        xs = np.flatnonzero(mask[y])
        xs = [x for x in xs if contrast[y, x] >= np.max(contrast[y, max(0, x-2):min(w, x+3)])]
        for x in sorted(xs, key=lambda x: contrast[y, x], reverse=True)[:3]:
            peaks.append((x, y, row_index, contrast[y, x]))
    if len(peaks) < 6:
        return LaneEstimate([], 0.0, False)
    xs, ys, row_ids, strength = np.asarray(peaks).T
    row_ids = row_ids.astype(int)
    groups = [np.flatnonzero(row_ids == row) for row in np.unique(row_ids)]
    tolerance = max(2, w * 0.014)
    rng = np.random.default_rng(42)
    best, best_score = None, -float("inf")
    for _ in range(250):
        i, j = rng.choice(len(xs), 2, replace=False)
        if abs(ys[i] - ys[j]) < 0.12 * h:
            continue
        slope = (xs[i] - xs[j]) / (ys[i] - ys[j])
        if abs(slope) > 3.5:
            continue
        intercept = xs[i] - slope * ys[i]
        errors = np.abs(slope * ys + intercept - xs)
        inliers = []
        for group in groups:
            k = group[np.argmin(errors[group])]
            if errors[k] <= tolerance:
                inliers.append(k)
        if len(inliers) < 5 or np.ptp(ys[inliers]) < 0.17 * h:
            continue
        bottom = slope * config.bottom * h + intercept
        if not -0.2 * w < bottom < 1.2 * w:
            continue
        score = (len(inliers) + 2 * np.minimum(strength[inliers] / 40, 1.5).mean()
                 - 0.3 * errors[inliers].mean()
                 - 3 * abs(bottom / w + config.target_offset_bottom - 0.5))
        if score > best_score:
            best, best_score = inliers, score
    if best is None:
        return LaneEstimate([], 0.0, False)
    coef = np.polyfit(ys[best], xs[best], 1)
    near, far = ys[best].max(), ys[best].min()
    error = np.mean(np.abs(np.polyval(coef, ys[best]) - xs[best]))
    confidence = min(1, len(best) / len(rows)) * max(0, 1 - error / (2 * tolerance))
    points = []
    for y in np.linspace(near, far, 8):
        fraction = (y / h - config.top) / (config.bottom - config.top)
        offset = config.target_offset_top + fraction * (config.target_offset_bottom - config.target_offset_top)
        x = np.polyval(coef, y) + w * offset
        if 0 <= x < w:
            points.append((float(x * original_w / w), float(y * original_h / h)))
    return LaneEstimate(points, float(confidence), len(points) >= 2 and confidence >= config.min_confidence)
