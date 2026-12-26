import pytest

from racer.control.controller import ControlConfig, Controller
from racer.core.models import LaneEstimate, STOP


@pytest.mark.parametrize("x,sign", [(100, -1), (320, 0), (540, 1)])
def test_steering_direction(x, sign):
    lane = LaneEstimate([(x, 320), (x, 210)], 1, True)
    command = Controller().compute(lane, 640)
    assert (command.steering > 0) - (command.steering < 0) == sign
    assert 0 <= command.throttle <= 1
    assert -1 <= command.steering <= 1


def test_invalid_lane_stops():
    assert Controller().compute(LaneEstimate([], 0, False), 640) == STOP


def test_turn_slows_down():
    controller = Controller()
    straight = controller.compute(LaneEstimate([(320, 320), (320, 210)], 1, True), 640)
    turn = controller.compute(LaneEstimate([(320, 320), (500, 210)], 1, True), 640)
    assert turn.throttle < straight.throttle


def test_invalid_configuration():
    with pytest.raises(ValueError):
        ControlConfig(max_throttle=2)
    with pytest.raises(ValueError):
        Controller().compute(LaneEstimate([], 0, False), 0)

