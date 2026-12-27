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



def floor_lane(points):
    return LaneEstimate([(640 + x * 0.377 * 1280 / z, 0.495 * 720 + 0.377 * 1280 / z) for x, z in points], 1, True)


@pytest.mark.parametrize("side", [-1, 0, 1])
def test_pursuit_turns_towards_the_path(side):
    lane = floor_lane([(side * 0.08 * z * z, z) for z in (1.5, 2.4, 3.3, 4.2)])
    command = Controller(ControlConfig(algorithm="pursuit")).compute(lane, 1280, 720)
    assert command.steering == pytest.approx(0) if side == 0 else command.steering * side > 0.1
    assert command.throttle > 0


def test_pursuit_offset_and_slowing():
    controller = Controller(ControlConfig(algorithm="pursuit", line_offset=-0.3))
    straight = controller.compute(floor_lane([(0, z) for z in (1.5, 2.4, 3.3)]), 1280, 720)
    bend = controller.compute(floor_lane([(0, 1.5), (-0.1, 2.4), (-0.9, 3.0)]), 1280, 720)
    assert straight.steering < 0
    assert bend.throttle < straight.throttle


def test_unknown_control_algorithm():
    with pytest.raises(ValueError):
        ControlConfig(algorithm="magic")


def test_right_bends_get_extra_room_but_left_bends_do_not():
    plain = Controller(ControlConfig(algorithm="pursuit", pursuit_gain=1.0))
    roomy = Controller(ControlConfig(algorithm="pursuit", pursuit_gain=1.0, right_bend_offset=0.3))
    bend = [(0, 1.5), (0.2, 2.4), (0.8, 3.1), (1.6, 3.5)]
    right, left = floor_lane(bend), floor_lane([(-x, z) for x, z in bend])
    assert roomy.compute(right, 1280, 720).steering < plain.compute(right, 1280, 720).steering
    assert roomy.compute(left, 1280, 720) == plain.compute(left, 1280, 720)


def test_left_bends_get_extra_room_but_right_bends_do_not():
    plain = Controller(ControlConfig(algorithm="pursuit", pursuit_gain=1.0))
    roomy = Controller(ControlConfig(algorithm="pursuit", pursuit_gain=1.0, left_bend_offset=0.3))
    bend = [(0, 1.5), (0.2, 2.4), (0.8, 3.1), (1.6, 3.5)]
    right, left = floor_lane(bend), floor_lane([(-x, z) for x, z in bend])
    assert roomy.compute(left, 1280, 720).steering > plain.compute(left, 1280, 720).steering
    assert roomy.compute(right, 1280, 720) == plain.compute(right, 1280, 720)
