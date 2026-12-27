"""Hold a steady speed by slowly trimming the throttle.

The car has no speed sensor. Speed is estimated from how far the dashes move
between frames on the floor, in camera heights per second. Anything doubtful
leaves the throttle as it was, or lets the trim fade out.
"""
import math

import numpy as np

WINDOW = 1.0         # seconds of motion averaged by the estimate
MAX_GAP = 0.12       # dashes repeat, so longer gaps between frames are ambiguous
MIN_SPEED = 0.6      # slower than this counts as stopped, stuck or held
MAX_SPEED = 6.0
MAX_MISMATCH = 0.2
STUCK_TRIM = 0.125   # one car throttle byte
FAST_WINDOW = 0.1    # seconds, to notice a surge quickly
SURGE_MARGIN = 0.3   # speed above the target before easing off at once
LOST_AFTER = 0.35    # seconds without a lane before starting again
AXLE = 0.7           # rear axle behind the camera
SHIFTS = np.arange(-0.04, 0.42, 0.01)
YAWS = np.arange(-0.06, 0.061, 0.01)


def dashes_only(points):
    """Drop the detector's extra point, which extends the nearest link.

    It stays still in the picture, so it would look like no movement.
    """
    if len(points) >= 3:
        (x0, y0), (x1, y1), (x2, y2) = points[:3]
        if abs((x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)) < 1e-3 * (abs(y2 - y0) + 1):
            return points[1:]
    return points


def forward_step(previous, current):
    """Distance driven between two sets of floor dashes, or None if unclear."""
    previous = previous[previous[:, 1] < 4.2]
    if len(previous) < 2 or len(current) < 2:
        return None
    x, z = previous[:, 0], previous[:, 1] + AXLE
    cos, sin = np.cos(YAWS)[:, None], np.sin(YAWS)[:, None]
    right = (x * cos - z * sin)[:, None, :, None] - current[:, 0]
    ahead = (x * sin + z * cos - AXLE)[:, None, :, None] - SHIFTS[:, None, None] - current[:, 1]
    miss = np.minimum(np.sqrt(right ** 2 + ahead ** 2).min(-1), 0.35).mean(-1)
    _, best = np.unravel_index(miss.argmin(), miss.shape)
    return float(SHIFTS[best]) if miss.min() < MAX_MISMATCH else None


class SpeedHold:
    """Slow, bounded throttle trim. Must be reset between runs."""

    def __init__(self, straight, bend, gain, trim_down, trim_up, ease_off=0.0):
        self.straight, self.bend, self.gain = straight, bend, gain
        self.trim_down, self.trim_up = trim_down, trim_up
        self.ease_off = ease_off  # most throttle to take away during a surge
        self.reset()

    def reset(self):
        self.trim = 0.0
        self.speed = self.fast_speed = None
        self._eased = 0.0
        self._points = self._time = self._measured = None
        self._sums = [0.0, 0.0, 0.0]  # distance, time, target * time

    def update(self, points, bend, now):
        """Return the trim for this frame. bend is 0 on a straight, 1 at most."""
        before = self._time
        trim = self._update(points, bend, now)
        if self.ease_off > 0 and before is not None and self._time is not None:
            self._ease(bend, self._time - before)
            trim = self.trim
        return trim - self._eased

    def _ease(self, bend, dt):
        """Leaving a slow climb, the slow trim is too high: drop it at once."""
        if not 0 < dt <= LOST_AFTER:
            self._eased = 0.0
            return
        target = self.straight + (self.bend - self.straight) * bend
        over = self.fast_speed - target if self.fast_speed is not None else 0.0
        if over > SURGE_MARGIN:
            self._eased = min(self.ease_off, self._eased + 6 * min(over, 2.0) * dt)
            if self.trim > 0:
                self.trim *= math.exp(-dt / 0.05)
        else:
            self._eased = max(0.0, self._eased - 1.5 * dt)

    def _update(self, points, bend, now):
        if not math.isfinite(now):
            return self.trim
        last, before = self._time, self._points
        if last is not None and (now < last or now - last > LOST_AFTER):
            self.reset()
            last = before = None
        points = np.asarray(points, dtype=float).reshape(-1, 2)
        self._time, self._points = now, points
        if last is None:
            self._measured = now
            return self.trim
        dt = now - last
        step = forward_step(before, points) if 0 < dt <= MAX_GAP else None
        if step is not None and step / dt <= 12:
            share = 1 - math.exp(-dt / FAST_WINDOW)
            old = self.fast_speed
            self.fast_speed = step / dt if old is None else old + share * (step / dt - old)
        elif step is None and now - self._measured > FAST_WINDOW:
            self.fast_speed = None
        if step is not None:
            keep = math.exp(-dt / WINDOW)
            target = self.straight + (self.bend - self.straight) * bend
            self._sums = [keep * total + new for total, new in zip(self._sums, (step, dt, target * dt))]
            self._measured = now
        elif now - self._measured > WINDOW:
            # Nothing to go on: forget the estimate and fade to the fixed throttle.
            self._sums = [0.0, 0.0, 0.0]
            self.speed = None
            self.trim *= math.exp(-dt / WINDOW)
            return self.trim
        distance, seconds, target = self._sums
        if step is None or seconds < 0.5 * WINDOW:
            return self.trim
        self.speed = distance / seconds
        if self.speed < MIN_SPEED:
            self.trim = min(self.trim, STUCK_TRIM)
        elif self.speed <= MAX_SPEED:
            error = min(0.8, target / seconds - self.speed)
            # Clearly too fast is worse than too slow, so back off harder.
            error = max(-3.0, error + 2 * min(0.0, error + 0.5))
            self.trim = max(-self.trim_down, min(self.trim_up, self.trim + self.gain * error * dt))
        return self.trim
