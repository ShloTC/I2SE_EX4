"""Review a recorded drive offline: lane, motion, edge distances and pauses.

    python -m racer.analyze runs/<run>/original.mp4 --config config/white_mat.json

Writes review.csv and review.png (a contact sheet) next to the video. Edge
distances are approximate and measured in camera heights.
"""
import argparse
import csv
from pathlib import Path

import cv2
import numpy as np

from racer.config import load_components
from racer.core.models import Frame
from racer.vision.dark_dashes import HORIZON
from racer.vision.overlay import draw_overlay

MOVING_PIXELS = 1.0  # floor movement between samples at 640 pixels wide


def floor_motion(previous, current):
    """Upper-quartile movement of floor features, in pixels."""
    h = previous.shape[0]
    mask = np.zeros_like(previous)
    mask[int(0.58 * h):int(0.95 * h)] = 255
    points = cv2.goodFeaturesToTrack(previous, 120, 0.02, 7, mask=mask)
    if points is None:
        return None
    moved, ok, _ = cv2.calcOpticalFlowPyrLK(previous, current, points, None)
    distance = np.linalg.norm(moved - points, axis=2)[ok == 1]
    # Reflections stay put while the mat moves, so do not use the median.
    return float(np.percentile(distance, 75)) if len(distance) >= 5 else None


def edge_distances(gray):
    """Distance from the camera to the nearest solid dark line on each side."""
    h, w = gray.shape
    y0, y1 = int(0.56 * h), int(0.97 * h)
    region = gray[y0:y1]
    dark = (cv2.subtract(cv2.medianBlur(region, 61), region) > 35).astype(np.uint8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(dark, connectivity=8)
    left = right = None
    for label in range(1, count):
        _, _, width, height, area = stats[label]
        if max(width, height) < 0.09 * w or area > 0.4 * width * height:
            continue
        ys, xs = np.nonzero(labels == label)
        depth = ys + y0 - HORIZON * h
        near = depth >= depth.max() - 6
        x = float(np.median((xs[near] - w / 2) / depth[near]))
        if x < 0:
            left = max(x, left) if left is not None else x
        else:
            right = min(x, right) if right is not None else x
    return left, right


def analyze(video, config=None, every=3):
    detector, controller = load_components(config)
    capture = cv2.VideoCapture(str(video))
    if not capture.isOpened():
        raise OSError(f"Could not open {video}")
    fps = capture.get(cv2.CAP_PROP_FPS) or 30.0
    total = max(1, int(capture.get(cv2.CAP_PROP_FRAME_COUNT)))
    tile_every = max(1, total // 12)
    rows, tiles, previous = [], [], None
    index = 0
    try:
        while True:
            ok, image = capture.read()
            if not ok:
                break
            frame = Frame(image, index, index / fps)
            lane = detector.detect(frame)
            command = controller.compute(lane, image.shape[1], image.shape[0])
            row = {"frame": index, "time": round(index / fps, 3), "valid": int(lane.valid),
                   "steering": round(command.steering, 3), "throttle": round(command.throttle, 3),
                   "motion": "", "left_edge": "", "right_edge": ""}
            if index % every == 0:
                gray = cv2.cvtColor(cv2.resize(image, (640, round(image.shape[0] * 640 / image.shape[1]))),
                                    cv2.COLOR_BGR2GRAY)
                if previous is not None:
                    motion = floor_motion(previous, gray)
                    row["motion"] = "" if motion is None else round(motion, 2)
                left, right = edge_distances(gray)
                row["left_edge"] = "" if left is None else round(left, 2)
                row["right_edge"] = "" if right is None else round(right, 2)
                previous = gray
            rows.append(row)
            if index % tile_every == 0 and len(tiles) < 12:
                tiles.append(cv2.resize(draw_overlay(frame, lane, command), (640, 360)))
            index += 1
    finally:
        capture.release()
    if not rows:
        raise ValueError("The video has no frames")
    return rows, tiles, fps


def longest_gap(rows):
    longest = current = 0
    for row in rows:
        current = 0 if row["valid"] else current + 1
        longest = max(longest, current)
    return longest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("video")
    parser.add_argument("--config")
    args = parser.parse_args(argv)
    try:
        rows, tiles, fps = analyze(args.video, args.config)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Error: {exc}\n")
    folder = Path(args.video).parent
    with (folder / "review.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, rows[0])
        writer.writeheader()
        writer.writerows(rows)
    while len(tiles) % 3:
        tiles.append(np.zeros_like(tiles[0]))
    cv2.imwrite(str(folder / "review.png"),
                np.vstack([np.hstack(tiles[i:i + 3]) for i in range(0, len(tiles), 3)]))
    motion = [row["motion"] for row in rows if row["motion"] != ""]
    steering = [row["steering"] for row in rows if row["valid"]]
    print(f"{len(rows)} frames, {len(rows) / fps:.1f} s")
    print(f"lane found: {sum(row['valid'] for row in rows)}/{len(rows)}, "
          f"longest loss {longest_gap(rows)} frames")
    if motion:
        print(f"moving: {sum(m > MOVING_PIXELS for m in motion)}/{len(motion)} samples, "
              f"median {np.median(motion):.2f} px")
    if steering:
        print(f"steering: {min(steering):+.2f} to {max(steering):+.2f}")
    for side in ("left_edge", "right_edge"):
        seen = [abs(row[side]) for row in rows if row[side] != ""]
        if seen:
            print(f"{side}: median {np.median(seen):.2f}, closest {min(seen):.2f} camera heights")


if __name__ == "__main__":
    main()
