"""Find the black dashed line on a light mat, ignoring solid lines and glare.

Dashes are picked by local contrast, shape and size, then linked into a chain
with plausible spacing. Distances use a flat-floor approximation measured in
camera heights, so solid edge lines and room clutter rarely form a chain.
"""
import cv2
import numpy as np

from racer.core.models import LaneEstimate

# Measured on the course car's 1280x720 camera with the car on the white mat.
HORIZON = 0.495        # fraction of image height
DASH_WIDTH = 0.167     # camera heights
FOCAL = 0.35           # rough focal length, fraction of image width
MAX_LINK = 2.0         # camera heights; the dashes are about 0.8 apart
MAX_TURN = np.radians(55)
MIN_DASHES = 3


def find_dashes(image, config):
    """Return dash centres as (x, y) in a 640-pixel-wide image, and its size."""
    height, width = image.shape[:2]
    small = cv2.resize(image, (640, max(20, round(height * 640 / width))), interpolation=cv2.INTER_AREA)
    h, w = small.shape[:2]
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    top, bottom = int(config.top * h), int(config.bottom * h)
    # Include a margin so the surface brightness is right at the region's edges.
    y0 = max(0, top - 30)
    region = gray[y0:min(h, bottom + 30)]
    surface = cv2.medianBlur(region, 61)
    mask = (cv2.subtract(surface, region) > config.dark_contrast).astype(np.uint8)
    mask[:top - y0] = 0
    mask[bottom - y0:] = 0
    _, _, stats, centres = cv2.connectedComponentsWithStats(mask, connectivity=8)
    dashes = []
    for (_, _, dash_w, dash_h, area), (x, y) in zip(stats[1:], centres[1:]):
        y += y0
        expected = DASH_WIDTH * (y - HORIZON * h)
        if expected <= 0 or area < 10 or area / (dash_w * dash_h) < 0.45:
            continue
        if 0.5 * expected <= dash_w <= 2.5 * expected and dash_h <= 3 * expected:
            dashes.append((float(x), float(y)))
    return dashes, (w, h)


def link_dashes(dashes, size):
    """Return the best near-to-far chain of dash indices."""
    if not dashes:
        return []
    w, h = size
    points = np.asarray(dashes)
    depth = points[:, 1] - HORIZON * h
    ground = np.column_stack(((points[:, 0] - w / 2) / depth, FOCAL * w / depth))
    order = np.argsort(ground[:, 1])
    # State is the last link, so each new link can be checked for a sharp turn.
    best = {}
    for k in order:
        # Prefer chains that start close to the car.
        best[(None, k)] = (1 - 0.3 * abs(ground[k, 0]) - 0.3 * (ground[k, 1] - ground[order[0], 1]), None)
    for position, k in enumerate(order):
        for j in order[:position]:
            step = ground[k] - ground[j]
            distance = float(np.hypot(*step))
            if not 0.3 <= distance <= MAX_LINK:
                continue
            heading = np.arctan2(step[0], step[1])
            for (i, end), (score, _) in list(best.items()):
                if end != j:
                    continue
                previous = 0.0
                if i is not None:
                    previous = np.arctan2(*(ground[j] - ground[i]))
                turn = abs(heading - previous)
                if turn > MAX_TURN:
                    continue
                total = score + 1 - 0.5 * turn - 0.2 * distance
                if (j, k) not in best or total > best[(j, k)][0]:
                    best[(j, k)] = (total, (i, j))
    state = max(best, key=lambda key: best[key][0])
    chain = []
    while state is not None:
        chain.append(int(state[1]))
        state = best[state][1]
    return chain[::-1]


def detect_dark_dashes(image, config):
    dashes, (w, h) = find_dashes(image, config)
    chain = link_dashes(dashes, (w, h))
    if len(chain) < 2:
        return LaneEstimate([], 0.0, False)
    points = [dashes[i] for i in chain]
    # Straight floor lines stay straight in the image, so extend the nearest
    # link to the bottom row. This keeps the near point steady between dashes.
    (x0, y0), (x1, y1) = points[:2]
    bottom = config.bottom * h
    if bottom - y0 > 1 and y0 - y1 > 1:
        points.insert(0, (x0 + (x0 - x1) * (bottom - y0) / (y0 - y1), bottom))
    result = []
    for x, y in points:
        fraction = (y / h - config.top) / (config.bottom - config.top)
        offset = config.target_offset_top + fraction * (config.target_offset_bottom - config.target_offset_top)
        x += offset * w
        if 0 <= x < w:
            result.append((x * image.shape[1] / w, y * image.shape[0] / h))
    confidence = min(1.0, len(chain) / 5)
    valid = len(chain) >= MIN_DASHES and len(result) >= 2 and confidence >= config.min_confidence
    return LaneEstimate(result, confidence, valid)
