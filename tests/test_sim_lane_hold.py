import threading

import numpy as np

from racer.adapters.donkey_sim import DonkeySimulator
from racer.control.controller import Controller
from racer.core.models import Frame, LaneEstimate
from racer.core.pipeline import run_session


class Source:
    fps = 20.0

    def __init__(self, length):
        self.length = length
        self.index = 0
        self.closed = False

    def read(self):
        if self.index >= self.length:
            return None
        frame = Frame(np.zeros((120, 160, 3), np.uint8), self.index, self.index / self.fps)
        self.index += 1
        return frame

    def close(self):
        self.closed = True


class Detector:
    def __init__(self, valid):
        self.valid = valid

    def detect(self, frame):
        if self.valid[frame.index]:
            return LaneEstimate([(85, 105), (90, 70)], 1, True)
        return LaneEstimate([], 0, False)


class Vehicle:
    lane_hold_frames = DonkeySimulator.lane_hold_frames

    def __init__(self):
        self.commands = []

    def start(self):
        pass

    def apply(self, command):
        self.commands.append(command)

    def stop(self):
        pass

    def close(self):
        pass


class Recorder:
    def __init__(self, *args, **kwargs):
        self.count = 0

    def write(self, *args):
        self.count += 1

    def close(self):
        pass

    def summary(self, data):
        self.result.update(data)


def run(monkeypatch, tmp_path, valid, vehicle):
    result = {}
    Recorder.result = result
    monkeypatch.setattr("racer.core.pipeline.AsyncRecorder", Recorder)
    reason = run_session(Source(len(valid)), vehicle, tmp_path, threading.Event(), Detector(valid), Controller())
    return reason, result


def test_sim_recovers_after_single_miss(monkeypatch, tmp_path):
    vehicle = Vehicle()
    reason, result = run(monkeypatch, tmp_path, [True, False, True], vehicle)
    assert reason == "end of source"
    assert result["sim_hold_frames"] == 1
    assert result["invalid_frames"] == 1
    assert len(vehicle.commands) == 3
    assert vehicle.commands[1].throttle <= 0.10
    assert vehicle.commands[1].steering == vehicle.commands[0].steering


def test_sim_stops_after_budget(monkeypatch, tmp_path):
    vehicle = Vehicle()
    reason, result = run(monkeypatch, tmp_path, [True] + [False] * 6, vehicle)
    assert reason == "lane lost"
    assert result["sim_hold_frames"] == 5
    assert len(vehicle.commands) == 6


def test_sim_never_starts_on_missing_lane(monkeypatch, tmp_path):
    vehicle = Vehicle()
    reason, result = run(monkeypatch, tmp_path, [False, True], vehicle)
    assert reason == "lane lost"
    assert result["sim_hold_frames"] == 0
    assert not vehicle.commands


def test_vehicle_without_sim_opt_in_stops_immediately(monkeypatch, tmp_path):
    class PhysicalVehicle(Vehicle):
        lane_hold_frames = 0
    vehicle = PhysicalVehicle()
    reason, result = run(monkeypatch, tmp_path, [True, False, True], vehicle)
    assert reason == "lane lost"
    assert result["sim_hold_frames"] == 0
    assert len(vehicle.commands) == 1
