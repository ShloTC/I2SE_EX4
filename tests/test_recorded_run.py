import cv2
import numpy as np
import pytest

from racer.adapters.recorded_run import RecordedRun


@pytest.mark.parametrize("log, expected", [("time,frame\n5.0,0\n5.04,1\n5.2,2\n", [0, 0.04, 0.2]), (None, [0, 0.05, 0.1])])
def test_uses_logged_times(tmp_path, log, expected):
    path = tmp_path / "original.mp4"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 20, (64, 48))
    if not writer.isOpened():
        pytest.skip("No video codec")
    for _ in range(3):
        writer.write(np.zeros((48, 64, 3), np.uint8))
    writer.release()
    if log:
        (tmp_path / "commands.csv").write_text(log)
    with RecordedRun(path) as source:
        assert [source.read().timestamp for _ in range(3)] == pytest.approx(expected, abs=0.002)
