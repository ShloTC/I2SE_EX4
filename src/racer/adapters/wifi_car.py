"""Adapter for the specific WiFi packet format in the course example.

The example protocol is hardware-specific. Verify all settings and the
onboard loss-of-command stop before enabling the adapter.
"""
import json
import math
import socket
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import cv2

from racer.core.models import ControlCommand, Frame, STOP


@dataclass(frozen=True)
class CarConfig:
    host: str = "172.16.11.1"
    port: int = 23458
    stream: str = "rtsp://172.16.11.1/live/ch00_1"
    steering_center: int = 128
    steering_left: int = 64
    steering_right: int = 192
    throttle_stop: int = 128
    throttle_forward: int = 138
    # Lowest byte that turns the wheels. Any forward command starts here.
    # None keeps a plain linear scale from throttle_stop.
    throttle_start: int | None = None
    command_timeout: float = 0.35
    frame_timeout: float = 0.5
    # Frames without a lane to drive through before stopping. 0 stops at once.
    lane_hold_frames: int = 0
    safety_confirmed: bool = False

    def __post_init__(self):
        for value in (self.steering_center, self.steering_left, self.steering_right,
                      self.throttle_stop, self.throttle_forward):
            if type(value) is not int or not 0 <= value <= 255:
                raise ValueError("Car control values must be bytes")
        if type(self.lane_hold_frames) is not int or not 0 <= self.lane_hold_frames <= 10:
            raise ValueError("Lane hold must be 0 to 10 frames")
        if self.throttle_start is not None:
            low, high = sorted((self.throttle_stop, self.throttle_forward))
            if (type(self.throttle_start) is not int or not low <= self.throttle_start <= high
                    or self.throttle_start == self.throttle_stop):
                raise ValueError("Throttle start must lie between stop and forward")
        if not 1 <= self.port <= 65535:
            raise ValueError("Invalid UDP port")
        if not self.stream.startswith("rtsp://"):
            raise ValueError("Expected an RTSP stream URL")
        if not all(math.isfinite(x) and x > 0 for x in (self.command_timeout, self.frame_timeout)):
            raise ValueError("Timeouts must be positive and finite")
        if self.steering_left == self.steering_right or self.throttle_stop == self.throttle_forward:
            raise ValueError("Calibrate distinct steering and throttle values")

    @classmethod
    def load(cls, path: str | Path):
        return cls(**json.loads(Path(path).read_text(encoding="utf-8")))


def packet_for(command: ControlCommand, config: CarConfig) -> bytes:
    center = config.steering_center
    endpoint = config.steering_right if command.steering >= 0 else config.steering_left
    steering = round(center + abs(command.steering) * (endpoint - center))
    start = config.throttle_stop
    if command.throttle > 0 and config.throttle_start is not None:
        start = config.throttle_start
    throttle = round(start + command.throttle * (config.throttle_forward - start))
    # Fixed header and checksum layout from the course's car example.
    packet = bytearray.fromhex("ca 47 d5 00 00 00 00 00 66 80 80 80 00 00 80 99")
    packet[9], packet[10] = steering, throttle
    packet[14] = packet[9] ^ packet[10] ^ packet[11]
    return bytes(packet)


class WifiCar:
    """Latest-frame camera reader and independent neutral-on-timeout heartbeat."""

    def __init__(self, config: CarConfig, armed_by_user: bool = False):
        if config.safety_confirmed is not True or not armed_by_user:
            raise PermissionError("Physical car requires --arm and verified safety settings")
        self.config = config
        self.lane_hold_frames = config.lane_hold_frames
        self.fps = 20.0
        self._condition = threading.Condition()
        self._stop_event = threading.Event()
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._sock.settimeout(0.1)
        self._epoch = time.monotonic()
        self._latest = None
        self._last_frame_at = None
        self._last_read_index = -1
        self._last_command_at = 0.0
        self._command = STOP
        self._active = False
        self._fault = None
        self._camera = threading.Thread(target=self._camera_loop, daemon=True)
        self._heartbeat = threading.Thread(target=self._send_loop, daemon=True)
        self._camera.start()
        self._heartbeat.start()

    def _camera_loop(self):
        cap = None
        try:
            cap = cv2.VideoCapture(self.config.stream, cv2.CAP_FFMPEG, [
                cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 3000,
                cv2.CAP_PROP_READ_TIMEOUT_MSEC, 3000,
            ])
            if not cap.isOpened():
                raise OSError("Could not open RTSP stream")
            fps = cap.get(cv2.CAP_PROP_FPS)
            if math.isfinite(fps) and fps > 0:
                self.fps = fps
            index = 0
            while not self._stop_event.is_set():
                ok, image = cap.read()
                if not ok or image is None:
                    raise OSError("Camera stream lost")
                now = time.monotonic()
                with self._condition:
                    self._latest = Frame(image, index, now - self._epoch)
                    self._last_frame_at = now
                    self._condition.notify_all()
                index += 1
        except Exception as exc:
            with self._condition:
                self._fault = str(exc)
                self._active = False
                self._condition.notify_all()
        finally:
            if cap is not None:
                cap.release()

    def _send_locked(self, command):
        self._sock.sendto(packet_for(command, self.config), (self.config.host, self.config.port))

    def _send_loop(self):
        while not self._stop_event.is_set():
            with self._condition:
                now = time.monotonic()
                fresh = (self._last_frame_at is not None
                         and now - self._last_frame_at <= self.config.frame_timeout
                         and now - self._last_command_at <= self.config.command_timeout)
                if not fresh:
                    self._active = False
                command = self._command if self._active and not self._fault else STOP
                try:
                    self._send_locked(command)
                except OSError as exc:
                    self._fault = f"UDP send failed: {exc}"
                    self._active = False
                    self._condition.notify_all()
            self._stop_event.wait(0.05)

    def read(self) -> Frame | None:
        deadline = time.monotonic() + 5
        with self._condition:
            while True:
                if self._fault:
                    raise OSError(self._fault)
                if self._stop_event.is_set():
                    return None
                if self._latest is not None and self._latest.index > self._last_read_index:
                    if time.monotonic() - self._last_frame_at > self.config.frame_timeout:
                        raise TimeoutError("Camera frame is stale")
                    self._last_read_index = self._latest.index
                    return self._latest
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError("No camera frame received")
                self._condition.wait(remaining)

    def start(self):
        with self._condition:
            if self._fault or self._last_frame_at is None:
                raise RuntimeError("Camera or connection is not ready")
            if time.monotonic() - self._last_frame_at > self.config.frame_timeout:
                raise TimeoutError("Camera frame is stale")
            self._command = STOP
            self._last_command_at = time.monotonic()
            self._active = True

    def apply(self, command: ControlCommand):
        with self._condition:
            if self._fault or not self._active:
                raise RuntimeError("Car is stopped or faulted")
            self._command = command
            self._last_command_at = time.monotonic()

    def stop(self):
        with self._condition:
            self._active = False
            self._command = STOP
            try:
                self._send_locked(STOP)
            except OSError as exc:
                self._fault = f"Stop packet failed: {exc}"

    def close(self):
        self.stop()
        self._stop_event.set()
        with self._condition:
            self._condition.notify_all()
        self._heartbeat.join(timeout=1)
        self._camera.join(timeout=1)
        self._sock.close()

