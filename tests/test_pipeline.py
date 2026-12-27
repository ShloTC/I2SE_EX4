import csv
import json
import threading
import time

import cv2
import numpy as np
import pytest

from racer.control.controller import Controller
from racer.core.models import Frame, LaneEstimate, STOP
from racer.core.pipeline import run_session


class Source:
    fps = 25.0

    def __init__(self):
        self.index = 0
        self.closed = False

    def read(self):
        if self.index == 3:
            return None
        f = Frame(np.zeros((120, 160, 3), np.uint8), self.index, self.index / self.fps)
        self.index += 1
        return f

    def close(self):
        self.closed = True


class Detector:
    def __init__(self, valid=True):
        self.valid = valid

    def detect(self, frame):
        return LaneEstimate([(80, 110), (80, 60)], 1, True) if self.valid else LaneEstimate([], 0, False)


class Vehicle:
    def __init__(self):
        self.commands = []
        self.started = False
        self.stopped = False
        self.closed = False

    def start(self):
        self.started = True

    def apply(self, command):
        self.commands.append(command)

    def stop(self):
        self.stopped = True

    def close(self):
        self.closed = True


@pytest.fixture
def codecs_available(tmp_path):
    writer = cv2.VideoWriter(str(tmp_path / "codec.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), 25, (160, 120))
    ok = writer.isOpened()
    writer.release()
    if not ok:
        pytest.skip("mp4v encoder unavailable")


def test_recorded_run(tmp_path, codecs_available):
    source = Source()
    reason = run_session(source, None, tmp_path / "run", threading.Event(), Detector(), Controller())
    assert reason == "end of source"
    assert source.closed
    with (tmp_path / "run/commands.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 3
    assert rows[1]["frame"] == "1"
    summary = json.loads((tmp_path / "run/summary.json").read_text())
    assert summary["frames"] == 3
    assert (tmp_path / "run/overlay.mp4").is_file()


def test_lane_loss_stops_vehicle(tmp_path, codecs_available):
    source, vehicle = Source(), Vehicle()
    reason = run_session(source, vehicle, tmp_path / "run", threading.Event(), Detector(False), Controller())
    assert reason == "lane lost"
    assert not vehicle.started
    assert not vehicle.commands
    assert vehicle.stopped and vehicle.closed and source.closed


def test_valid_closed_loop(tmp_path, codecs_available):
    source, vehicle = Source(), Vehicle()
    run_session(source, vehicle, tmp_path / "run", threading.Event(), Detector(), Controller())
    assert vehicle.started and vehicle.stopped and vehicle.closed
    assert len(vehicle.commands) == 3


def test_existing_output_does_not_overwrite_and_stops(tmp_path):
    out = tmp_path / "run"
    out.mkdir()
    marker = out / "keep.txt"
    marker.write_text("keep")
    source, vehicle = Source(), Vehicle()
    with pytest.raises(FileExistsError):
        run_session(source, vehicle, out, threading.Event(), Detector(), Controller())
    assert vehicle.stopped and vehicle.closed and source.closed
    assert marker.read_text() == "keep"


def test_stop_requested_before_run(tmp_path, codecs_available):
    event = threading.Event()
    event.set()
    source = Source()
    assert run_session(source, None, tmp_path / "run", event, Detector(), Controller()) == "operator stop"
    assert source.closed



def test_time_limit_starts_with_the_drive(tmp_path, codecs_available):
    class SlowStart(Source):
        def read(self):
            if self.index == 0:
                time.sleep(0.3)
            return super().read()

    vehicle = Vehicle()
    reason = run_session(SlowStart(), vehicle, tmp_path / "run", threading.Event(), Detector(),
                         Controller(), seconds=0.2)
    assert reason == "end of source"
    assert len(vehicle.commands) == 3
