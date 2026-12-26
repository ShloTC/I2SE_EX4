import json
from pathlib import Path

from racer.control.controller import ControlConfig, Controller
from racer.vision.lane_detector import LaneDetector, VisionConfig


def load_components(path=None):
    data = json.loads(Path(path).read_text(encoding="utf-8")) if path else {}
    unknown = set(data) - {"vision", "control"}
    if unknown:
        raise ValueError(f"Unknown configuration sections: {sorted(unknown)}")
    return (LaneDetector(VisionConfig(**data.get("vision", {}))),
            Controller(ControlConfig(**data.get("control", {}))))

