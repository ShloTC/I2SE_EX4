import json
import threading
import urllib.error
import urllib.request

import cv2
import numpy as np
import pytest

from racer.core.models import ControlCommand, Frame, LaneEstimate
from racer.vision.finish_line import LapCounter
from racer.web.server import RunManager, make_server


def test_manager_runs_and_stops():
    entered = threading.Event()

    def run(event, on_frame):
        entered.set()
        event.wait(2)
        return "operator stop"

    manager = RunManager(run)
    assert manager.start()
    assert entered.wait(2)
    assert not manager.start()
    manager.stop()
    manager.wait(2)
    assert manager.status()["state"] == "stopped"


def test_manager_reports_failure():
    def fail(event, on_frame):
        raise ValueError("bad input")

    manager = RunManager(fail)
    manager.start()
    manager.wait(2)
    assert manager.status()["state"] == "fault"
    assert manager.status()["error"] == "bad input"


def test_server_requires_token():
    with pytest.raises(ValueError):
        make_server(("127.0.0.1", 0), "", RunManager(None))


def test_http_auth():
    manager = RunManager(lambda event, callback: "end of source")
    server = make_server(("127.0.0.1", 0), "a-long-test-token", manager)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_port}/status"
    try:
        with pytest.raises(urllib.error.HTTPError) as error:
            urllib.request.urlopen(url, timeout=2)
        assert error.value.code == 401
        request = urllib.request.Request(url, headers={"Authorization": "Bearer a-long-test-token"})
        with urllib.request.urlopen(request, timeout=2) as response:
            assert json.load(response)["state"] == "stopped"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(2)



def test_status_reports_driving_and_laps():
    ready, finish = threading.Event(), threading.Event()
    image = np.full((720, 1280, 3), 140, np.uint8)
    lane = LaneEstimate([(640, 690), (640, 500)], 1, True)

    def run(event, on_frame):
        on_frame(image, 1, True, Frame(image, 0, 5.0), lane, ControlCommand(-0.5, 0.2))
        on_frame(image, 2, True, Frame(image, 1, 8.0), lane, ControlCommand(-0.5, 0.2))
        ready.set()
        finish.wait(2)
        return "time limit"

    manager = RunManager(run)
    manager.start()
    assert ready.wait(2)
    manager.mark_lap()
    status = manager.status()
    assert (status["steering"], status["elapsed"], status["laps"]) == (-0.5, 3.0, [3.0])
    assert len(status["path"]) == 2
    assert manager.preview().startswith(b"\xff\xd8")
    finish.set()
    manager.wait(2)
    assert manager.status()["throttle"] == 0


def test_replay_needs_a_video():
    assert not RunManager(lambda event, callback: "end of source").start("replay")


def test_finish_line_counts_once_per_crossing():
    plain = np.full((720, 1280, 3), 140, np.uint8)
    line = plain.copy()
    cv2.line(line, (300, 560), (900, 560), (170, 170, 60), 14)
    laps = LapCounter()
    for i in range(800):
        time = i / 25
        laps.update(line if time % 15 < 0.3 else plain, time)
    assert laps.laps == pytest.approx([15, 15], abs=0.2)
