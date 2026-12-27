import cv2
import numpy as np
import pytest

from racer.analyze import edge_distances, floor_motion, longest_gap


def textured(shift=0):
    rng = np.random.default_rng(1)
    image = cv2.GaussianBlur(rng.integers(0, 255, (360, 640), np.uint8), (0, 0), 3)
    return np.roll(cv2.normalize(image, None, 0, 255, cv2.NORM_MINMAX), shift, axis=1)


@pytest.mark.parametrize("shift", [0, 4])
def test_motion_matches_floor_movement(shift):
    assert floor_motion(textured(), textured(shift)) == pytest.approx(shift, abs=0.3)


def test_edges_are_reported_by_side():
    image = np.full((360, 640), 140, np.uint8)
    cv2.line(image, (20, 330), (270, 215), 15, 5)
    cv2.line(image, (560, 330), (370, 215), 15, 5)
    left, right = edge_distances(image)
    assert left < 0 < right
    assert abs(left) > right


def test_no_edges_on_a_blank_floor():
    assert edge_distances(np.full((360, 640), 140, np.uint8)) == (None, None)


def test_longest_gap():
    assert longest_gap([{"valid": v} for v in (1, 0, 0, 1, 0)]) == 2
