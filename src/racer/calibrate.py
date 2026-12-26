"""Tune white-line detection against manually labelled video points."""
import argparse
import csv
import json
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np

from racer.adapters.video_file import VideoFileSource
from racer.vision.lane_detector import LaneDetector, VisionConfig


def load_labels(path):
    labels = {}
    with Path(path).open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        if not {"frame", "y", "x"} <= set(reader.fieldnames or []):
            raise ValueError("Labels must have frame,y,x columns")
        for row in reader:
            index, y, x = int(row["frame"]), float(row["y"]), float(row["x"])
            if index < 0 or not 0 <= x < 1 or not 0 <= y < 1:
                raise ValueError("Use nonnegative frames and normalized x,y in [0, 1)")
            labels.setdefault(index, []).append((y, x))
    if not labels:
        raise ValueError("No labels supplied")
    return labels


def score_lane(lane, labels, width, height):
    """Return normalized absolute error sum and missing point count."""
    if not lane.valid:
        return float(len(labels)), len(labels)
    points = sorted((y / height, x / width) for x, y in lane.centerline)
    ys, xs = zip(*points)
    error, missing = 0.0, 0
    for y, x in labels:
        if y < ys[0] or y > ys[-1]:
            error += 1.0
            missing += 1
        else:
            error += abs(float(np.interp(y, ys, xs)) - x)
    return error, missing


def evaluate(video, labels, configs):
    detectors = [LaneDetector(config) for config in configs]
    totals = [[0.0, 0] for _ in configs]
    seen = 0
    last_label = max(labels)
    with VideoFileSource(video) as source:
        while (frame := source.read()) is not None:
            if frame.index in labels:
                height, width = frame.image.shape[:2]
                points = labels[frame.index]
                seen += len(points)
                for detector, total in zip(detectors, totals):
                    error, missing = score_lane(detector.detect(frame), points, width, height)
                    total[0] += error
                    total[1] += missing
            if frame.index >= last_label:
                break
    if seen != sum(map(len, labels.values())):
        raise ValueError("Some labelled frames are beyond the end of the video")
    return [{"mean_error": error / seen, "missing_points": missing, "points": seen}
            for error, missing in totals]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", required=True)
    parser.add_argument("--labels", required=True, help="CSV with frame,y,x normalized coordinates")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output", help="New vision/control JSON configuration")
    mode.add_argument("--check-config", help="Evaluate an existing configuration on these labels")
    args = parser.parse_args(argv)
    configs = [replace(VisionConfig(), hsv_ranges=(((0, 0, value), (179, saturation, 255)),),
                       min_confidence=confidence)
               for value in (130, 155, 180) for saturation in (60, 85, 110)
               for confidence in (0.35, 0.45, 0.55)]
    try:
        labels = load_labels(args.labels)
        if args.check_config:
            data = json.loads(Path(args.check_config).read_text(encoding="utf-8"))
            result = evaluate(args.video, labels, [VisionConfig(**data.get("vision", {}))])
            print(json.dumps(result[0], indent=2))
            return
        results = evaluate(args.video, labels, configs)
        best = min(range(len(results)), key=lambda i: results[i]["mean_error"])
        output = Path(args.output)
        with output.open("x", encoding="utf-8") as handle:
            json.dump({"vision": asdict(configs[best]), "control": {}}, handle, indent=2)
        print(json.dumps({"selected": results[best], "candidates": len(results),
                          "config": str(output)}, indent=2))
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Error: {exc}\n")


if __name__ == "__main__":
    main()
