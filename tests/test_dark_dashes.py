import cv2
import numpy as np
import pytest

from racer.core.models import Frame
from racer.vision.dark_dashes import DASH_WIDTH, FOCAL, HORIZON
from racer.vision.lane_detector import LaneDetector, VisionConfig

W, H = 1280, 720


def floor(x, z):
    """Project a floor point, in camera heights, into the image."""
    depth = FOCAL * W / z
    return W / 2 + x * depth, HORIZON * H + depth


def mat(centre=lambda z: 0.0, dashes=True, edges=True, glare=False):
    image = np.full((H, W, 3), 140, np.uint8)
    if edges:
        for side in (-1.8, 1.8):
            points = [floor(centre(z) + side, z) for z in np.linspace(1.0, 7, 60)]
            cv2.polylines(image, [np.array(points, np.int32)], False, (15, 15, 15), 8)
    if dashes:
        for z in np.arange(1.3, 6.5, 0.83):
            half = DASH_WIDTH / 2
            corners = [floor(centre(q) + s * half, q) for q, s in
                       ((z, -1), (z, 1), (z + 0.45, 1), (z + 0.45, -1))]
            cv2.fillPoly(image, [np.array(corners, np.int32)], (15, 15, 15))
    if glare:
        for x in (430, 480, 530, 615):
            cv2.line(image, (x, 440), (x, 660), (250, 250, 250), 14)
    return image


def detect(image):
    return LaneDetector(VisionConfig(algorithm="dark_dashes")).detect(Frame(image, 0, 0))


@pytest.mark.parametrize("offset", [-0.6, 0.0, 0.6])
def test_follows_dashes_between_solid_edges_and_glare(offset):
    lane = detect(mat(lambda z: offset, glare=True))
    assert lane.valid
    x, y = lane.centerline[0]
    assert x == pytest.approx(W / 2 + offset * (y - HORIZON * H), abs=15)


@pytest.mark.parametrize("direction", [-1, 1])
def test_follows_a_curve(direction):
    lane = detect(mat(lambda z: direction * 0.08 * z ** 2))
    assert lane.valid
    assert direction * (lane.centerline[-1][0] - W / 2) > 10


@pytest.mark.parametrize("direction", [-1, 1])
def test_follows_dashes_that_cross_in_front_of_the_car(direction):
    image = np.full((H, W, 3), 140, np.uint8)
    for start in np.arange(-0.4, 4, 0.89):
        corners = [floor(direction * x, 2.2 + 0.15 * x + s * DASH_WIDTH / 2) for x, s in
                   ((start, -1), (start + 0.53, -1), (start + 0.53, 1), (start, 1))]
        cv2.fillPoly(image, [np.array(corners, np.int32)], (15, 15, 15))
    lane = detect(image)
    assert lane.valid
    assert direction * (lane.centerline[-1][0] - lane.centerline[0][0]) > 200


def test_solid_edges_alone_are_not_a_lane():
    assert not detect(mat(dashes=False)).valid


def test_blank_and_dark_frames_are_invalid():
    assert not detect(mat(dashes=False, edges=False)).valid
    assert not detect(np.zeros((H, W, 3), np.uint8)).valid


def test_invalid_contrast():
    with pytest.raises(ValueError):
        VisionConfig(dark_contrast=0)


def test_keeps_to_the_dashes_when_an_edge_breaks_up():
    good = mat(lambda z: 0.5)
    broken = mat(lambda z: 0.5, edges=False)
    for z in np.arange(1.3, 6.5, 0.83):  # left edge in dash-like pieces, nearer the middle
        corners = [floor(-0.45 + s * DASH_WIDTH / 2, q) for q, s in ((z, -1), (z, 1), (z + 0.5, 1), (z + 0.5, -1))]
        cv2.fillPoly(broken, [np.array(corners, np.int32)], (15, 15, 15))
    config = VisionConfig(algorithm="dark_dashes")
    assert LaneDetector(config).detect(Frame(broken, 1, 0)).centerline[0][0] < W / 2  # fooled without memory
    detector = LaneDetector(config)
    detector.detect(Frame(good, 0, 0))
    assert detector.detect(Frame(broken, 1, 0)).centerline[0][0] > W / 2


def test_two_dashes_are_enough_only_while_following():
    image = np.full((H, W, 3), 140, np.uint8)
    for z in (1.5, 2.33):
        corners = [floor(s * DASH_WIDTH / 2, q) for q, s in ((z, -1), (z, 1), (z + 0.45, 1), (z + 0.45, -1))]
        cv2.fillPoly(image, [np.array(corners, np.int32)], (15, 15, 15))
    detector = LaneDetector(VisionConfig(algorithm="dark_dashes"))
    assert not detector.detect(Frame(image, 0, 0)).valid
    assert detector.detect(Frame(mat(), 1, 0)).valid
    assert detector.detect(Frame(image, 2, 0)).valid
    detector.detect(Frame(mat(lambda z: 1.2), 3, 0))
    assert not detector.detect(Frame(image, 40, 0)).valid


def test_dashes_on_a_dark_floor_are_ignored():
    dark = (mat() * 0.5).astype(np.uint8)
    for brightness, found in ((0, True), (90, False)):
        config = VisionConfig(algorithm="dark_dashes", min_surface=brightness)
        assert LaneDetector(config).detect(Frame(dark, 0, 0)).valid is found
    config = VisionConfig(algorithm="dark_dashes", min_surface=90)
    assert LaneDetector(config).detect(Frame(mat(), 0, 0)).valid


def test_long_dashes_need_a_longer_limit():
    image = np.full((H, W, 3), 160, np.uint8)
    for z in np.arange(1.2, 6, 1.7):
        corners = [floor(s * DASH_WIDTH / 2, q) for q, s in ((z, -1), (z, 1), (z + 1.2, 1), (z + 1.2, -1))]
        cv2.fillPoly(image, [np.array(corners, np.int32)], (15, 15, 15))
    frame = Frame(image, 0, 0)
    assert not LaneDetector(VisionConfig(algorithm="dark_dashes")).detect(frame).valid
    lane = LaneDetector(VisionConfig(algorithm="dark_dashes", max_dash=1.7)).detect(frame)
    assert lane.valid and abs(lane.centerline[0][0] - W / 2) < 15
