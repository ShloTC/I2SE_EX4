import pytest

from racer.calibrate import evaluate, load_labels, score_lane
from racer.core.models import LaneEstimate
from racer.vision.lane_detector import VisionConfig


def test_load_normalized_labels(tmp_path):
    path = tmp_path / "labels.csv"
    path.write_text("frame,y,x\n2,0.7,0.4\n2,0.8,0.5\n", encoding="utf-8")
    assert load_labels(path) == {2: [(0.7, 0.4), (0.8, 0.5)]}


@pytest.mark.parametrize("content", ["frame,y,x\n-1,0.5,0.5\n",
                                      "frame,y,x\n0,0.5,1\n", "x,y\n0,0\n"])
def test_bad_labels(tmp_path, content):
    path = tmp_path / "labels.csv"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(ValueError):
        load_labels(path)


def test_score_interpolates_and_penalizes_missing():
    lane = LaneEstimate([(50, 90), (30, 50)], 0.9, True)
    error, missing = score_lane(lane, [(0.7, 0.4), (0.3, 0.5)], 100, 100)
    assert error == pytest.approx(1.0)
    assert missing == 1
    assert score_lane(LaneEstimate([], 0, False), [(0.7, 0.4)], 100, 100) == (1, 1)


def test_label_beyond_video_is_rejected(monkeypatch):
    class EmptyVideo:
        def __init__(self, path):
            pass
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass
        def read(self):
            return None
    monkeypatch.setattr("racer.calibrate.VideoFileSource", EmptyVideo)
    with pytest.raises(ValueError, match="beyond"):
        evaluate("unused", {10: [(0.7, 0.5)]}, [VisionConfig()])


def test_check_config_does_not_write_output(tmp_path, monkeypatch, capsys):
    from racer.calibrate import main
    labels = tmp_path / "labels.csv"
    labels.write_text("frame,y,x\n0,0.7,0.5\n", encoding="utf-8")
    config = tmp_path / "config.json"
    config.write_text('{"vision": {"min_confidence": 0.6}}', encoding="utf-8")
    def fake_evaluate(video, points, configs):
        assert configs[0].min_confidence == 0.6
        return [{"mean_error": 0.1, "missing_points": 0, "points": 1}]
    monkeypatch.setattr("racer.calibrate.evaluate", fake_evaluate)
    main(["--video", "unused", "--labels", str(labels), "--check-config", str(config)])
    assert '"mean_error": 0.1' in capsys.readouterr().out
