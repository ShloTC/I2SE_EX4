import csv
import json
import queue
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2

from racer.core.models import ControlCommand, Frame, LaneEstimate


OVERLAY_WIDTH = 640


class Recorder:
    def __init__(self, output: str | Path, fps: float):
        if not 0 < fps < 1000:
            raise ValueError("Invalid recording frame rate")
        self.path = Path(output)
        self.path.mkdir(parents=True, exist_ok=False)
        self.fps = fps
        self._raw = None
        self._overlay = None
        self._size = None
        # The two videos are encoded side by side. One after the other takes
        # nearly a whole frame period and could fill the queue during a run.
        self._pool = ThreadPoolExecutor(1)
        self._csv_file = (self.path / "commands.csv").open("w", newline="", encoding="utf-8")
        self._csv = csv.writer(self._csv_file)
        self._csv.writerow(["time", "frame", "wheel", "speed"])
        self._telemetry_file = (self.path / "telemetry.csv").open("w", newline="", encoding="utf-8")
        self._telemetry = csv.writer(self._telemetry_file)
        self._telemetry.writerow(["frame", "cte", "speed", "hit", "last_lap_time"])
        self.count = 0

    def _writer(self, name, size):
        writer = cv2.VideoWriter(str(self.path / name), cv2.VideoWriter_fourcc(*"mp4v"), self.fps, size)
        if not writer.isOpened():
            writer.release()
            raise OSError(f"Could not create {name}. Check the OpenCV video codecs.")
        return writer

    def write(self, frame: Frame, overlay, command: ControlCommand, lane: LaneEstimate, info=None):
        size = (frame.image.shape[1], frame.image.shape[0])
        if overlay.shape != frame.image.shape:
            raise ValueError("Overlay and source dimensions differ")
        if self._size is None:
            self._size = size
            self._raw = self._writer("original.mp4", size)
            # A smaller overlay takes a quarter of the work. Recording two full
            # videos slowed a run on the laptop and made the car swerve.
            scale = min(1.0, OVERLAY_WIDTH / size[0])
            self._overlay_size = (round(size[0] * scale / 2) * 2, round(size[1] * scale / 2) * 2)
            self._overlay = self._writer("overlay.mp4", self._overlay_size)
        if size != self._size:
            raise ValueError("Video dimensions changed during recording")
        if self._overlay_size != size:
            overlay = cv2.resize(overlay, self._overlay_size, interpolation=cv2.INTER_AREA)
        pending = self._pool.submit(self._overlay.write, overlay)
        self._raw.write(frame.image)
        pending.result()
        self._csv.writerow([f"{frame.timestamp:.6f}", frame.index,
                            f"{50 + 50 * command.steering:.2f}", f"{100 * command.throttle:.2f}"])
        if info:
            self._telemetry.writerow([frame.index, info.get("cte", ""), info.get("speed", ""),
                                      info.get("hit", ""), info.get("last_lap_time", "")])
        self.count += 1

    def summary(self, data: dict):
        (self.path / "summary.json").write_text(json.dumps(data, indent=2), encoding="utf-8")

    def close(self):
        self._pool.shutdown()
        if self._raw is not None:
            self._raw.release()
        if self._overlay is not None:
            self._overlay.release()
        self._csv_file.close()
        self._telemetry_file.close()


class AsyncRecorder:
    """Encode video off the control loop. Never silently drop frames."""

    def __init__(self, output, fps, live=False):
        self._recorder = Recorder(output, fps)
        self._queue = queue.Queue(maxsize=64)
        self._error = None
        self._live = live
        self.count = 0
        self._thread = threading.Thread(target=self._work, daemon=True)
        self._thread.start()

    def _work(self):
        while True:
            item = self._queue.get()
            if item is None:
                return
            if self._error is None:
                try:
                    self._recorder.write(*item)
                except Exception as exc:
                    self._error = exc

    def write(self, frame, overlay, command, lane, info=None):
        if self._error:
            raise OSError("Video recording failed") from self._error
        try:
            self._queue.put((frame, overlay, command, lane, dict(info) if info else None),
                            timeout=0.1 if self._live else 5)
        except queue.Full as exc:
            raise OSError("Recording backlog exceeded; stopping without dropping frames") from exc
        self.count += 1

    def close(self):
        self._queue.put(None)
        self._thread.join()
        self._recorder.close()
        if self._error:
            raise OSError("Video recording failed") from self._error

    def summary(self, data):
        self._recorder.summary(data)

