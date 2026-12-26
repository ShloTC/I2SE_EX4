from unittest.mock import patch

import numpy as np
import pytest

from racer.adapters.video_file import VideoFileSource


def test_reads_frames_in_order():
    image = np.zeros((4, 4, 3), dtype=np.uint8)
    with patch("racer.adapters.video_file.cv2.VideoCapture") as factory:
        capture = factory.return_value
        capture.isOpened.return_value = True
        capture.get.return_value = 25.0
        capture.read.side_effect = [(True, image), (True, image), (False, None)]
        with VideoFileSource("example.mp4") as source:
            first, second = source.read(), source.read()
            assert first.index == 0
            assert second.index == 1
            assert second.timestamp == pytest.approx(0.04)
            assert source.read() is None
        capture.release.assert_called_once()
        with pytest.raises(RuntimeError):
            source.read()


def test_missing_video_releases_capture():
    with patch("racer.adapters.video_file.cv2.VideoCapture") as factory:
        factory.return_value.isOpened.return_value = False
        with pytest.raises(OSError):
            VideoFileSource("missing.mp4")
        factory.return_value.release.assert_called_once()


@pytest.mark.parametrize("fps", [0, -1, float("nan"), float("inf")])
def test_invalid_fps(fps):
    with patch("racer.adapters.video_file.cv2.VideoCapture") as factory:
        factory.return_value.isOpened.return_value = True
        factory.return_value.get.return_value = fps
        with pytest.raises(ValueError):
            VideoFileSource("bad.mp4")
        factory.return_value.release.assert_called_once()

