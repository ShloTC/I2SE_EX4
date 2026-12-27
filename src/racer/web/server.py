import hmac
import ipaddress
import json
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import cv2

from racer.control.controller import floor_path
from racer.vision.finish_line import LapCounter


PAGE = (Path(__file__).parent / "page.html").read_text(encoding="utf-8")


POWER = Path("/sys/class/power_supply")
ROUTES = Path("/proc/net/route")
HEALTH_SECONDS = 5  # how long a battery and Wi-Fi reading is reused
FPS_SECONDS = 2


def read_battery(root=POWER):
    """Laptop battery percentage and whether it is on mains power, or (None, None)."""
    try:
        battery = sorted(root.glob("BAT*"))[0]
        charge = int((battery / "capacity").read_text())
        return charge, (battery / "status").read_text().strip() != "Discharging"
    except (OSError, ValueError, IndexError):
        return None, None


def on_network(host, routes=ROUTES):
    """Whether this laptop is on the host's own network. Sends nothing to it."""
    try:
        target = int.from_bytes(ipaddress.IPv4Address(host).packed, "little")
        for line in routes.read_text().splitlines()[1:]:
            fields = line.split()
            network, mask = int(fields[1], 16), int(fields[7], 16)
            if mask and target & mask == network:
                return True
        return False
    except (OSError, ValueError, IndexError):
        return None


class RunManager:
    """Runs one session at a time and keeps the latest state for the page."""

    def __init__(self, run, replay=None, limit=None, replay_limit=None, car_host=None):
        self._run, self._replay = run, replay
        self._limits = {"drive": limit, "replay": replay_limit}
        self._car_host = car_host
        self._health, self._health_at = (None, None, None), None
        self._lock = threading.Lock()
        self._event = threading.Event()
        self._thread = None
        self._state, self._mode, self._error = "stopped", "drive", None
        self._reason = None  # why the last run ended
        self._started_at = 0.0
        self._reset()

    def _reset(self):
        self._frames, self._image, self._preview = 0, None, None
        self._command, self._lane_valid, self._path = None, False, []
        self._time = self._first_time = 0.0
        self._laps = LapCounter()
        self._arrivals = deque(maxlen=128)
        self._first_arrival = None

    def start(self, mode="drive"):
        run = self._replay if mode == "replay" else self._run
        with self._lock:
            if run is None or self._state in ("running", "stopping"):
                return False
            self._event = threading.Event()
            self._reset()
            self._state, self._mode, self._error = "running", mode, None
            self._reason, self._started_at = None, time.monotonic()
            self._thread = threading.Thread(target=self._worker, args=(run,), daemon=True)
            self._thread.start()
            return True

    def _worker(self, run):
        try:
            reason = run(self._event, self._on_frame)
            with self._lock:
                if reason == "end of source" and self._event.is_set():
                    reason = "operator stop"  # a replay stopped between frames
                self._state, self._reason = "stopped", reason
                self._error = None if reason in ("end of source", "time limit", "operator stop") else reason
        except Exception as exc:
            with self._lock:
                self._state, self._reason = "fault", "fault"
                self._error = str(exc) or type(exc).__name__

    def _on_frame(self, image, count, valid, frame=None, lane=None, command=None):
        path = []
        if lane is not None:
            height, width = image.shape[:2]
            path = [(round(x, 2), round(z, 2)) for x, z in floor_path(lane, width, height)]
        now = time.monotonic()
        with self._lock:
            self._arrivals.append(now)
            if self._first_arrival is None:
                self._first_arrival = now
            # Encoding waits until the page asks, to keep the control loop fast.
            self._frames, self._image, self._preview = count, image, None
            self._lane_valid, self._command, self._path = valid, command, path
            if frame is not None:
                if count == 1:
                    self._first_time = frame.timestamp
                self._time = frame.timestamp - self._first_time
                self._laps.update(frame.image, self._time)

    def mark_lap(self):
        with self._lock:
            if self._state == "running":
                self._laps.mark(self._time, force=True)

    def stop(self):
        with self._lock:
            if self._state == "running":
                self._state = "stopping"
                self._event.set()

    def wait(self, timeout=None):
        thread = self._thread
        if thread is not None:
            thread.join(timeout)

    def _fps(self, now):
        """Frames processed per second lately; None until there is enough to tell."""
        if self._state != "running" or self._first_arrival is None or now - self._first_arrival < 1:
            return None
        recent = sum(1 for x in self._arrivals if now - x < FPS_SECONDS)
        return round(recent / min(FPS_SECONDS, now - self._first_arrival), 1)

    def status(self):
        now = time.monotonic()
        # Read outside the lock, so a slow battery reading cannot hold up a stop.
        if self._health_at is None or now - self._health_at > HEALTH_SECONDS:
            self._health_at = now
            self._health = (*read_battery(), on_network(self._car_host) if self._car_host else None)
        battery, plugged, car_link = self._health
        with self._lock:
            moving = self._command if self._state == "running" else None
            return {"state": self._state, "mode": self._mode, "frames": self._frames,
                    "error": self._error, "valid": bool(self._lane_valid),
                    "steering": moving.steering if moving else 0.0,
                    "throttle": moving.throttle if moving else 0.0,
                    "elapsed": round(self._time, 2), "laps": [round(x, 2) for x in self._laps.laps],
                    "lap_elapsed": round(self._time - self._laps.lap_start, 2),
                    "path": self._path, "replay": self._replay is not None,
                    "reason": self._reason, "limit": self._limits[self._mode],
                    "drive_limit": self._limits["drive"], "fps": self._fps(now),
                    "waited": round(now - self._started_at, 1) if self._state == "running" and not self._frames else None,
                    "car": self._car_host is not None, "car_link": car_link,
                    "battery": battery, "plugged": plugged}

    def preview(self):
        with self._lock:
            image, encoded = self._image, self._preview
        if encoded is None and image is not None:
            width = min(640, image.shape[1])
            small = cv2.resize(image, (width, max(1, round(image.shape[0] * width / image.shape[1]))))
            ok, data = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 70])
            encoded = data.tobytes() if ok else None
            with self._lock:
                if self._image is image:
                    self._preview = encoded
        return encoded


def make_server(address, token, manager):
    if not token or len(token) < 16:
        raise ValueError("RACER_WEB_TOKEN must contain at least 16 characters")

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def respond(self, status, body=b"", content_type="text/plain; charset=utf-8"):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def authorized(self):
            supplied = self.headers.get("Authorization", "")
            return hmac.compare_digest(supplied.encode(), ("Bearer " + token).encode())

        def do_GET(self):
            if self.path == "/":
                return self.respond(200, PAGE.encode(), "text/html; charset=utf-8")
            if not self.authorized():
                return self.respond(401, b"Unauthorized")
            if self.path == "/status":
                return self.respond(200, json.dumps(manager.status()).encode(), "application/json")
            if self.path == "/preview":
                image = manager.preview()
                return self.respond(200, image, "image/jpeg") if image else self.respond(404)
            return self.respond(404)

        def do_POST(self):
            if not self.authorized():
                return self.respond(401, b"Unauthorized")
            if self.path == "/start":
                return self.respond(200 if manager.start() else 409)
            if self.path == "/replay":
                return self.respond(200 if manager.start("replay") else 409)
            if self.path == "/lap":
                manager.mark_lap()
                return self.respond(200)
            if self.path == "/stop":
                manager.stop()
                return self.respond(200)
            return self.respond(404)

    return ThreadingHTTPServer(address, Handler)

