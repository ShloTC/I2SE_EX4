import math
from pathlib import Path

import cv2

from racer.core.models import Frame


class VideoFileSource:
    def __init__(self, path: str | Path):
        self._capture = cv2.VideoCapture(str(path))
        self._index = 0
        self._closed = False

        if not self._capture.isOpened():
            self._capture.release()
            raise OSError(f"Could not open video: {path}")

        self.fps = self._capture.get(cv2.CAP_PROP_FPS)

        if not math.isfinite(self.fps) or self.fps <= 0:
            self._capture.release()
            raise ValueError("Video has an invalid frame rate")

    def read(self) -> Frame | None:
        if self._closed:
            raise RuntimeError("Video source is closed")

        success, image = self._capture.read()

        if not success or image is None:
            return None

        frame = Frame(
            image=image,
            index=self._index,
            timestamp=self._index / self.fps,
        )

        self._index += 1
        return frame

    def close(self) -> None:
        if not self._closed:
            self._capture.release()
            self._closed = True

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()