import threading

import numpy as np
import pytest

from racer.adapters.wifi_car import CarConfig, packet_for
from racer.core import pipeline
from racer.core.models import ControlCommand, Frame, LaneEstimate, STOP
from racer.core.recovery import BACK_AT_LEAST, BACK_AT_MOST, PAUSE, SEEN, TRIES, Recovery

LANE = LaneEstimate([(5, 9), (5, 5)], 1, True)
LOST = LaneEstimate([], 0, False)


def test_reverse_packet_is_opt_in_and_gentle():
    back = ControlCommand(1.0, 0.0, reverse=True)
    with pytest.raises(ValueError):
        packet_for(back, CarConfig())
    assert packet_for(back, CarConfig(throttle_reverse=118))[10] == 118
    for bad in (128, 140, 60):
        with pytest.raises(ValueError):
            CarConfig(throttle_reverse=bad)
    with pytest.raises(ValueError):
        ControlCommand(0, 0.5, reverse=True)


@pytest.mark.parametrize("turning, backing", [(-0.9, 1.0), (0.9, -1.0)])
def test_backs_up_with_opposite_lock_then_stops_before_driving(turning, backing):
    recovery = Recovery()
    assert recovery.begin(turning)
    commands = []
    while recovery.active:
        commands.append(recovery.step(len(commands) > PAUSE + 4))
    assert commands[:PAUSE] == [STOP] * PAUSE
    reversing = [c for c in commands if c.reverse]
    assert len(reversing) >= BACK_AT_LEAST - 1 and {c.steering for c in reversing} == {backing}
    assert commands[-PAUSE:] == [STOP] * PAUSE


def test_gives_up():
    recovery = Recovery()
    assert not recovery.begin(0.1)  # lost on a straight: just stop
    for _ in range(TRIES):
        assert recovery.begin(1.0)
        for _ in range(PAUSE + BACK_AT_MOST):
            assert recovery.step(False) is not None
        assert recovery.step(False) is None
    assert not recovery.begin(1.0)


class Source:
    fps = 25

    def __init__(self, lanes):
        self.lanes, self.index = lanes, 0

    def read(self):
        if self.index == len(self.lanes):
            return None
        self.index += 1
        return Frame(np.zeros((10, 10, 3), np.uint8), self.index - 1, self.index / 25)

    def close(self):
        pass


class Vehicle:
    lane_hold_frames = 2

    def __init__(self, can_reverse):
        self.can_reverse, self.commands = can_reverse, []

    def start(self):
        pass

    def apply(self, command):
        self.commands.append(command)

    def stop(self):
        self.commands.append(STOP)

    def close(self):
        pass


@pytest.mark.parametrize("can_reverse, reason", [(True, "end of source"), (False, "lane lost")])
def test_run_recovers_only_when_allowed(tmp_path, monkeypatch, can_reverse, reason):
    lanes = [LANE] * 5 + [LOST] * 14 + [LANE] * 40

    class Detector:
        def detect(self, frame):
            return lanes[frame.index]

    class Driver:
        def reset(self):
            pass

        def compute(self, lane, *args, **kwargs):
            return ControlCommand(-0.8, 0.2) if lane.valid else STOP

    class Recorder:
        count = 0

        def __init__(self, *args, **kwargs):
            pass

        def write(self, *args):
            self.count += 1

        def close(self):
            pass

        def summary(self, data):
            pass

    monkeypatch.setattr(pipeline, "AsyncRecorder", Recorder)
    vehicle = Vehicle(can_reverse)
    assert pipeline.run_session(Source(lanes), vehicle, tmp_path, threading.Event(), Detector(), Driver()) == reason
    assert any(c.reverse for c in vehicle.commands) == can_reverse
    if can_reverse:
        assert vehicle.commands[-2].throttle == 0.2  # driving again at the end
