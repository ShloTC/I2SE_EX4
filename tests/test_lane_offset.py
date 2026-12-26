import cv2
import numpy as np
import pytest

from racer.core.models import Frame
from racer.vision.lane_detector import LaneDetector, VisionConfig


def test_offset_interpolates_and_clamps():
    detector = LaneDetector(VisionConfig(target_offset_top=0.1, target_offset_bottom=0.4))
    assert detector._target_offset(0) == pytest.approx(0.1)
    assert detector._target_offset(1) == pytest.approx(0.4)
    assert detector._target_offset((detector.config.top + detector.config.bottom) / 2) == pytest.approx(0.25)


@pytest.mark.parametrize("offset", [-1.01, 1.01, float("nan")])
def test_invalid_offset(offset):
    with pytest.raises(ValueError):
        VisionConfig(target_offset_bottom=offset)


def test_target_moves_right_of_marking():
    image = np.zeros((360, 640, 3), np.uint8)
    for y in range(210, 325, 20):
        cv2.rectangle(image, (316, y), (324, y + 11), (255, 255, 255), -1)
    frame = Frame(image, 0, 0)
    marking = LaneDetector().detect(frame)
    target = LaneDetector(VisionConfig(target_offset_top=0.1, target_offset_bottom=0.1)).detect(frame)
    assert marking.valid and target.valid
    assert target.centerline[0][0] - marking.centerline[0][0] == pytest.approx(64)
    assert target.centerline[-1][0] - marking.centerline[-1][0] == pytest.approx(64)
