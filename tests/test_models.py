import numpy as np
import pytest

from racer.core.models import ControlCommand, Frame, LaneEstimate, STOP


def test_frame():
    image = np.zeros((10, 20, 3), dtype=np.uint8)
    frame = Frame(image, 2, 0.08)
    assert frame.image is image
    assert frame.index == 2
    assert frame.timestamp == 0.08


def test_valid_lane():
    assert LaneEstimate([(160, 220), (155, 180)], 0.95, True).valid


def test_invalid_confidence():
    with pytest.raises(ValueError):
        LaneEstimate([], 1.5, False)


def test_valid_lane_needs_points():
    with pytest.raises(ValueError):
        LaneEstimate([(1, 2)], 0.8, True)


def test_valid_command():
    assert ControlCommand(0.3, 0.5).steering == 0.3
    assert STOP.throttle == 0


@pytest.mark.parametrize("steering,throttle", [
    (-1.1, 0.5), (1.1, 0.5), (0, -0.1), (0, 1.1), (float("nan"), 0),
])
def test_invalid_command(steering, throttle):
    with pytest.raises(ValueError):
        ControlCommand(steering, throttle)

