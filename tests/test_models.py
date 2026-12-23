import pytest

from racer.core.models import LaneEstimate


def test_valid_lane():
    lane = LaneEstimate(
        centerline=[(160, 220), (155, 180)],
        confidence=0.95,
        valid=True,
    )
    assert lane.valid


def test_invalid_confidence():
    with pytest.raises(ValueError):
        LaneEstimate(
            centerline=[(160, 220), (155, 180)],
            confidence=1.5,
            valid=True,
        )

from racer.core.models import ControlCommand


def test_valid_command():
    command = ControlCommand(steering=0.3, throttle=0.5)
    assert command.steering == 0.3


@pytest.mark.parametrize("steering, throttle", [
    (-1.1, 0.5),
    (1.1, 0.5),
    (0.0, -0.1),
    (0.0, 1.1),
])
def test_invalid_command(steering, throttle):
    with pytest.raises(ValueError):
        ControlCommand(steering, throttle)