import time

import cv2
import numpy as np

from racer.core.models import ControlCommand, Frame


class DonkeySimulator:
    """Gymnasium adapter. Simulator observations are RGB, internal images BGR."""

    fps = 20.0  # nominal recording rate; simulator timing can vary
    # Simulator only. The physical adapter still stops at the first invalid frame.
    lane_hold_frames = 5

    def __init__(self, exe: str | None = None, env_id: str = "donkey-generated-track-v0", env=None):
        if env is None:
            try:
                import gymnasium as gym
                import gym_donkeycar  # noqa: F401 (registers environments)
            except ImportError as exc:
                raise RuntimeError("Install simulator extras with pip install -e '.[sim]'") from exc
            conf = {"exe_path": exe} if exe else {}
            env = gym.make(env_id, conf=conf)
        self.env = env
        self._image = None
        self._index = 0
        self._active = False
        self._done = False
        self.info = {}
        try:
            image, self.info = self.env.reset()
            self._image = self._to_bgr(image)
        except Exception:
            self.env.close()
            raise

    @staticmethod
    def _to_bgr(image):
        if image.ndim != 3 or image.shape[2] != 3:
            raise ValueError("Expected an RGB simulator image")
        return cv2.cvtColor(image, cv2.COLOR_RGB2BGR)

    def read(self) -> Frame | None:
        if self._done or self._image is None:
            return None
        frame = Frame(self._image, self._index, self._index / self.fps)
        self._index += 1
        self._image = None
        return frame

    @property
    def episode_ended(self):
        return self._done

    def start(self):
        if self._done:
            raise RuntimeError("Simulator episode has ended")
        self._active = True

    def apply(self, command: ControlCommand):
        if not self._active or self._done:
            raise RuntimeError("Simulator is not active")
        action = np.array([command.steering, command.throttle], dtype=np.float32)
        image, _, terminated, truncated, self.info = self.env.step(action)
        self._done = bool(terminated or truncated)
        self._image = None if self._done else self._to_bgr(image)

    def stop(self):
        if self._active:
            self._active = False
            if not self._done:
                # Request zero throttle before closing the episode.
                try:
                    self.env.step(np.zeros(2, dtype=np.float32))
                except Exception:
                    pass

    def close(self):
        self.stop()
        self.env.close()

