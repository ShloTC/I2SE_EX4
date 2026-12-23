from unittest.mock import patch

import numpy as np

from racer.adapters.video_file import VideoFileSource


def test_reads_frames_in_order():
    image = np.zeros((4, 4, 3), dtype=np.uint8)

    with patch("racer.adapters.video_file.cv2.VideoCapture") as factory:
        capture = factory.return_value
        capture.isOpened.return_value = True
        capture.get.return_value = 25.0
        capture.read.side_effect = [
            (True, image),
            (True, image),
            (False, None),
        ]

        with VideoFileSource("example.mp4") as source:
            first = source.read()
            second = source.read()

            assert first is not None
            assert second is not None
            assert first.index == 0
            assert second.index == 1
            assert second.timestamp == 0.04
            assert source.read() is None

        capture.release.assert_called_once()