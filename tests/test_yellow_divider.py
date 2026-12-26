import cv2
import numpy as np
import pytest

from racer.core.models import Frame
from racer.vision.lane_detector import LaneDetector, VisionConfig


def config():
    return VisionConfig(algorithm="yellow_divider", hsv_ranges=(((15, 70, 100), (40, 255, 255)),),
                        target_offset_top=0.17, target_offset_bottom=0.44)


@pytest.mark.parametrize("road", [(65, 65, 60), (100, 115, 120)])
def test_divider_with_white_edge_and_different_road_colors(road):
    image = np.full((120, 160, 3), road, dtype=np.uint8)
    cv2.line(image, (12, 108), (57, 68), (20, 200, 240), 2)
    cv2.line(image, (150, 108), (102, 68), (230, 230, 230), 2)
    lane = LaneDetector(config()).detect(Frame(image, 0, 0))
    assert lane.valid
    assert 0.42 < lane.centerline[0][0] / 160 < 0.62


def test_uniform_yellow_road_is_not_a_divider():
    image = np.full((120, 160, 3), (100, 120, 150), dtype=np.uint8)
    lane = LaneDetector(config()).detect(Frame(image, 0, 0))
    assert not lane.valid


def test_blank_frame_is_invalid():
    assert not LaneDetector(config()).detect(Frame(np.zeros((120, 160, 3), np.uint8), 0, 0)).valid


def test_unknown_algorithm_is_rejected():
    with pytest.raises(ValueError, match="algorithm"):
        VisionConfig(algorithm="unknown")
