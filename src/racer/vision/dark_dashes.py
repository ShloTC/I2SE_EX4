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
DASH_WIDTH = 0.167     # camera heights, used to draw test images
# Chosen so dashes seen end-on and sideways come out equally long (0.53).
FOCAL = 0.377          # fraction of image width
MAX_LINK = 2.0         # camera heights; the dashes are about 0.8 apart
MAX_TURN = np.radians(55)
MAX_FIRST_TURN = np.radians(100)  # the car may be pointing across the line
MIN_DASHES = 3


def to_floor(points, width, height):
    """Image points as (right, forward) floor points, in camera heights."""
    return [((x - width / 2) / (y - HORIZON * height), FOCAL * width / (y - HORIZON * height))
            for x, y in points if y - HORIZON * height > 1]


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
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    dashes = []
    for contour in contours:
        area = cv2.contourArea(contour)
        if len(contour) < 6 or area < 6:
            continue
        outline = contour[:, 0, :].astype(np.float32) + (0, y0)
        depth = outline[:, 1] - HORIZON * h
        floor = np.column_stack(((outline[:, 0] - w / 2) / depth, FOCAL * w / depth))
        _, sides, _ = cv2.minAreaRect(floor.astype(np.float32))
        short, long = sorted(sides)
        # One pixel covers more floor far away, and the wide lens stretches
        # dashes near the sides, so allow for both.
        across = 1 / depth.mean()
        along = FOCAL * w / depth.mean() ** 2
        side = abs(outline[:, 0].mean() - w / 2) / (w / 2)
        if not (0.05 <= short <= 0.40 + (1 + side) * along
                and 0.15 <= long <= config.max_dash + (2 + 4 * side) * along + across):
            continue
        if area < 0.4 * cv2.contourArea(cv2.convexHull(contour)):
            continue
        dashes.append((float(outline[:, 0].mean()), float(outline[:, 1].mean())))
    return dashes, (w, h)


def surface_brightness(image, points, width):
    """Median brightness around the nearest dashes."""
    scale = image.shape[1] / width
    patches = []
    for x, y in points[:4]:
        top, left = max(0, int((y - 14) * scale)), max(0, int((x - 30) * scale))
        patch = image[top:int((y + 15) * scale):4, left:int((x + 31) * scale):4]
        if patch.size:
            patches.append(np.median(patch @ (0.114, 0.587, 0.299)))
    return float(np.median(patches)) if patches else 0.0


def distance_to_path(points, path):
    """Distance from each floor point to a line of floor points."""
    start, step = path[:-1], np.diff(path, axis=0)
    along = np.einsum("ijk,jk->ij", points[:, None] - start, step) / np.maximum((step ** 2).sum(1), 1e-9)
    nearest = start + np.clip(along, 0, 1)[..., None] * step
    return np.linalg.norm(points[:, None] - nearest, axis=2).min(1)


def link_dashes(dashes, size, previous=None):
    """Return the best near-to-far chain of dash indices.

    previous is the last frame's path on the floor. Staying close to it stops
    an edge line broken up by glare from being taken for the dashes.
    """
    if not dashes:
        return []
    w, h = size
    points = np.asarray(dashes)
    depth = points[:, 1] - HORIZON * h
    ground = np.column_stack(((points[:, 0] - w / 2) / depth, FOCAL * w / depth))
    order = np.argsort(ground[:, 1])
    jump = np.zeros(len(ground))
    if previous is not None and len(previous) >= 2:
        jump = 0.9 * np.clip(distance_to_path(ground, np.asarray(previous)) - 0.6, 0, 1.5)
    # State is the last link, so each new link can be checked for a sharp turn.
    best = {}
    for k in order:
        # Prefer chains that start close to the car.
        best[(None, k)] = (1 - 0.3 * abs(ground[k, 0]) - 0.3 * (ground[k, 1] - ground[order[0], 1]) - jump[k], None)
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
                last_heading = 0.0
                if i is not None:
                    last_heading = np.arctan2(*(ground[j] - ground[i]))
                turn = abs(heading - last_heading)
                if turn > (MAX_FIRST_TURN if i is None else MAX_TURN):
                    continue
                total = score + 1 - 0.5 * turn - 0.2 * distance - jump[k]
                if (j, k) not in best or total > best[(j, k)][0]:
                    best[(j, k)] = (total, (i, j))
    state = max(best, key=lambda key: best[key][0])
    chain = []
    while state is not None:
        chain.append(int(state[1]))
        state = best[state][1]
    return chain[::-1]


def detect_dark_dashes(image, config, previous=None):
    dashes, (w, h) = find_dashes(image, config)
    chain = link_dashes(dashes, (w, h), previous)
    following = False
    if previous is not None and len(chain) < MIN_DASHES:
        # Two dashes are enough if they lie where the line just was.
        floor = np.asarray(to_floor([dashes[i] for i in chain], w, h))
        following = len(chain) == 2 and distance_to_path(floor, np.asarray(previous)).max() < 0.6
        if not following:
            chain = link_dashes(dashes, (w, h))  # nothing near the old path
    if len(chain) < 2:
        return LaneEstimate([], 0.0, False)
    points = [dashes[i] for i in chain]
    if config.min_surface and surface_brightness(image, points, w) < config.min_surface:
        return LaneEstimate([], 0.0, False)
    # Straight floor lines stay straight in the image, so extend the nearest
    # link to the bottom row. This keeps the near point steady between dashes.
    (x0, y0), (x1, y1) = points[:2]
    bottom = config.bottom * h
    # Skip this on tight curves, where the extension would shoot off sideways.
    if bottom - y0 > 1 and abs(x0 - x1) < 2 * (y0 - y1):
        points.insert(0, (x0 + (x0 - x1) * (bottom - y0) / (y0 - y1), bottom))
    result = []
    for x, y in points:
        fraction = (y / h - config.top) / (config.bottom - config.top)
        offset = config.target_offset_top + fraction * (config.target_offset_bottom - config.target_offset_top)
        x += offset * w
        if 0 <= x < w:
            result.append((x * image.shape[1] / w, y * image.shape[0] / h))
    confidence = min(1.0, len(chain) / 5)
    valid = len(result) >= 2 and (following or len(chain) >= MIN_DASHES and confidence >= config.min_confidence)
    return LaneEstimate(result, confidence, valid)
