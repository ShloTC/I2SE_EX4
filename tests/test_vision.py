import cv2
import numpy as np
import pytest

from racer.core.models import Frame, LaneEstimate, STOP
from racer.vision.lane_detector import LaneDetector, VisionConfig
from racer.vision.overlay import draw_overlay


def test_detects_dashed_center_line():
    image = np.zeros((360, 640, 3), np.uint8)
    for y in range(210, 325, 20):
        x = int(320 + (270 - y) * 0.2)
        cv2.rectangle(image, (x - 4, y), (x + 4, y + 11), (255, 255, 255), -1)
    estimate = LaneDetector().detect(Frame(image, 0, 0))
    assert estimate.valid
    assert len(estimate.centerline) == 8
    assert all(270 < x < 355 for x, _ in estimate.centerline)


def test_blank_frame_is_invalid():
    estimate = LaneDetector().detect(Frame(np.zeros((360, 640, 3), np.uint8), 0, 0))
    assert not estimate.valid
    assert estimate.confidence == 0


def test_invalid_shape_is_rejected():
    assert not LaneDetector().detect(Frame(np.zeros((20, 20), np.uint8), 0, 0)).valid


@pytest.mark.parametrize("config", [{"top": 0.95}, {"bands": 1}, {"tolerance": 0}, {"trials": 0}])
def test_invalid_config(config):
    with pytest.raises(ValueError):
        VisionConfig(**config)


def test_overlay_does_not_modify_original():
    image = np.zeros((120, 160, 3), np.uint8)
    frame = Frame(image, 0, 0)
    overlay = draw_overlay(frame, LaneEstimate([(80, 110), (80, 50)], 1, True), STOP)
    assert overlay.any()
    assert not image.any()
    assert overlay.shape == image.shape

