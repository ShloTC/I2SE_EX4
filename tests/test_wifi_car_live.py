"""Live behaviour of WifiCar against a fake camera and a local UDP listener."""
import socket
import threading
import time

import numpy as np
import pytest

from racer.adapters import wifi_car
from racer.adapters.wifi_car import CarConfig, WifiCar, packet_for
from racer.core.models import ControlCommand, STOP

IMAGE = np.zeros((72, 128, 3), np.uint8)


class Camera:
    """Each opening follows one plan: frames to deliver, then 'fail', 'freeze' or 'run'."""

    def __init__(self, *plans):
        self.plans, self.opened, self.release_freeze = list(plans), 0, threading.Event()
        self.params = []

    def __call__(self, url, api, params):
        assert "127.0.0.1" in url
        self.params.append(params)
        plan = self.plans[min(self.opened, len(self.plans) - 1)]
        self.opened += 1
        outer = self

        class Capture:
            left = plan[0]

            def isOpened(self):
                return plan[1] != "refuse"

            def get(self, prop):
                return 25.0

            def read(self):
                if self.left == 0 and plan[1] == "fail":
                    return False, None
                if self.left == 0 and plan[1] == "freeze":
                    outer.release_freeze.wait(5)
                    self.left = -1
                self.left -= 1
                time.sleep(0.01)
                return True, IMAGE

            def release(self):
                pass

        return Capture()


@pytest.fixture
def listener():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("127.0.0.1", 0))
    sock.settimeout(1)
    yield sock
    sock.close()


@pytest.fixture
def make_car(monkeypatch, listener):
    cars = []

    def make(camera, cancel=None):
        monkeypatch.setattr(wifi_car.cv2, "VideoCapture", camera)
        monkeypatch.setattr(wifi_car, "STEADY_SECONDS", 0.1)
        config = CarConfig(host="127.0.0.1", port=listener.getsockname()[1],
                           stream="rtsp://127.0.0.1/x", safety_confirmed=True)
        cars.append(WifiCar(config, armed_by_user=True, cancel=cancel))
        return cars[-1]

    yield make
    for car in cars:
        car.close()


def test_command_is_sent_without_waiting_for_the_heartbeat(make_car, listener):
    camera = Camera((0, "run"))
    car = make_car(camera)
    car.read()
    car.start()
    delays = []
    for i in range(20):
        car.read()
        command = ControlCommand((i + 1) / 40, 0.5)
        expected = packet_for(command, car.config)
        sent = time.monotonic()
        car.apply(command)
        while listener.recv(64) != expected:
            pass
        delays.append(time.monotonic() - sent)
    assert sorted(delays)[10] < 0.01
    assert wifi_car.cv2.CAP_PROP_N_THREADS in camera.params[0]


def test_stream_is_reopened_before_the_first_drive(make_car):
    camera = Camera((0, "refuse"), (3, "fail"), (0, "run"))
    car = make_car(camera)
    first = car.read()
    assert camera.opened == 3
    assert first.index > 3  # indexes keep rising across openings
    car.start()


def test_reopening_is_limited(make_car, monkeypatch):
    monkeypatch.setattr(wifi_car, "START_RETRIES", 1)
    camera = Camera((0, "refuse"))
    with pytest.raises(OSError, match="Could not open"):
        make_car(camera).read()
    assert camera.opened == 2


def test_failure_after_driving_is_final(make_car):
    camera = Camera((40, "fail"), (0, "run"))
    car = make_car(camera)
    car.read()
    car.start()
    with pytest.raises(OSError, match="lost"):
        while True:
            car.read()
    time.sleep(0.7)
    assert camera.opened == 1
    with pytest.raises(RuntimeError):
        car.apply(ControlCommand(0, 0.5))


def test_freeze_while_driving_stops_and_does_not_resume(make_car, listener):
    camera = Camera((40, "freeze"))
    car = make_car(camera)
    drive = ControlCommand(0, 0.5)
    car.read()
    car.start()
    with pytest.raises(OSError, match="froze"):
        while True:
            car.apply(drive)
            car.read()
    camera.release_freeze.set()  # the video comes back
    time.sleep(0.15)
    with pytest.raises(RuntimeError):
        car.apply(drive)
    listener.setblocking(False)
    packets = []
    try:
        while True:
            packets.append(listener.recv(64))
    except BlockingIOError:
        pass
    assert packets[-1] == packet_for(STOP, car.config)


def test_operator_stop_while_connecting(make_car):
    cancel = threading.Event()
    car = make_car(Camera((0, "freeze")), cancel)
    threading.Timer(0.1, cancel.set).start()
    before = time.monotonic()
    assert car.read() is None
    assert time.monotonic() - before < 1


def test_send_error_while_driving_is_a_fault(make_car, monkeypatch):
    car = make_car(Camera((0, "run")))
    car.read()
    car.start()

    def fail(command):
        raise OSError("network down")

    monkeypatch.setattr(car, "_send_locked", fail)
    with pytest.raises((OSError, RuntimeError)):
        car.apply(ControlCommand(0, 0.5))
    with pytest.raises(OSError, match="UDP"):
        car.read()
