"""Count laps from the turquoise line drawn across the white mat."""
import cv2
import numpy as np


def turquoise_width(image):
    """Widest turquoise mark on the nearby floor, as a fraction of the image."""
    small = cv2.resize(image, (320, 180))[112:176]
    mask = cv2.inRange(cv2.cvtColor(small, cv2.COLOR_BGR2HSV), (78, 60, 60), (100, 255, 255))
    _, _, stats, _ = cv2.connectedComponentsWithStats(mask)
    return max((int(s[2]) for s in stats[1:] if s[4] > 40), default=0) / 320


class LapCounter:
    def __init__(self, minimum_lap=10.0, width=0.18):
        self.minimum_lap, self.width = minimum_lap, width
        self.laps = []
        self._start = self._last_hit = None

    @property
    def lap_start(self):
        return self._start or 0.0

    def update(self, image, time):
        if self._start is None:
            self._start = time
        hit = turquoise_width(image) >= self.width
        # Two sightings close together, so one noisy frame cannot count a lap.
        if hit and self._last_hit is not None and time - self._last_hit < 0.4:
            self.mark(time)
        if hit:
            self._last_hit = time

    def mark(self, time, force=False):
        if self._start is not None and time - self._start >= (1.0 if force else self.minimum_lap):
            self.laps.append(time - self._start)
            self._start = time
