"""Convert local Penn Action clips into MediaPipe sequences for PoseFit.

The original Penn Action coordinates are not the coordinates emitted by the
webcam.  This exporter deliberately runs the same lightweight MediaPipe pose
configuration as the live API, so the later specialist learns the format it
will receive in OBS/webcam use.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from scipy.io import loadmat

from inference.app.services.pose import PoseService

WINDOW = 45
ACTION_MAP = {
    "bench_press": "bench_press",
    "pullup": "pull_up",
    "pushup": "other",
    "squat": "other",
    "situp": "other",
}
PENN_FROM_MEDIAPIPE = (0, 11, 12, 13, 14, 15, 16, 23, 24, 25, 26, 27, 28)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(r"C:\Users\admin\Desktop\Penn_Action"))
    parser.add_argument("--output", type=Path, default=Path("artifacts/penn_mediapipe_bench_pull"))
    parser.add_argument("--stride", type=int, default=2, help="Use every Nth source frame (default: 2).")
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def media_pipe_features(landmarks: list[list[float]]) -> np.ndarray:
    """Exact feature mapping used by PennBenchPullSpecialist at runtime."""
    array = np.asarray(landmarks, dtype=np.float32)
    if array.shape != (33, 4):
        raise ValueError(f"Expected MediaPipe (33,4), received {array.shape}")
    chosen = array[list(PENN_FROM_MEDIAPIPE)]
    points, visibility = chosen[:, :2], chosen[:, 3]
    center = (points[7] + points[8]) / 2
    scale = np.linalg.norm(points[1] - points[2])
    if scale < 1e-5:
        scale = max(float(np.linalg.norm(points[7] - points[8])), 1.0)
    points = (points - center) / scale
    return np.concatenate((points.reshape(-1), visibility)).astype(np.float32)


def process_clip(
    pose: PoseService, frames_dir: Path, stride: int
) -> tuple[np.ndarray, int]:
    features: list[np.ndarray] = []
    frame_paths = sorted(frames_dir.glob("*.jpg"))
    for index, frame_path in enumerate(frame_paths):
        if index % stride:
            continue
        image = cv2.imread(str(frame_path))
        if image is None:
            continue
        detected = pose.process(image, draw=False)
        if detected.pose_detected:
            features.append(media_pipe_features(detected.relevant_landmarks))
    if not features:
        return np.empty((0, 39), dtype=np.float32), len(frame_paths)
    return np.stack(features).astype(np.float32), len(frame_paths)


def valid_existing_sequence(path: Path) -> bool:
    """Avoid preserving a partial archive after an interrupted extraction."""
    try:
        with np.load(path) as item:
            features = np.asarray(item["features"])
            return features.ndim == 2 and features.shape[1] == 39 and len(features) >= 10
    except Exception:
        return False


def main() -> None:
    args = parse_args()
    if not (args.root / "labels").is_dir() or not (args.root / "frames").is_dir():
        raise SystemExit(f"Penn Action labels/frames were not found under {args.root}")
    if args.stride < 1:
        raise SystemExit("--stride must be at least 1")

    counters = {"written": 0, "skipped": 0, "rejected": 0, "by_split": {}}
    pose = PoseService()
    try:
        labels = sorted((args.root / "labels").glob("*.mat"))
        relevant = []
        for label_path in labels:
            annotation = loadmat(label_path, squeeze_me=True)
            label = ACTION_MAP.get(str(annotation["action"]))
            if label:
                split = "train" if int(annotation["train"]) == 1 else "test"
                relevant.append((label_path.stem, label, split))
        print(f"Preparing {len(relevant)} Penn Action clips with MediaPipe landmarks.")
        for index, (clip_id, label, split) in enumerate(relevant, start=1):
            destination = args.output / "sequences" / split / label / f"{clip_id}.npz"
            if destination.exists() and not args.overwrite:
                if valid_existing_sequence(destination):
                    counters["skipped"] += 1
                    continue
                # A process can be interrupted while np.savez_compressed is
                # writing.  Regenerate only that invalid generated cache item.
                destination.unlink()
            sequence, source_frames = process_clip(
                pose, args.root / "frames" / clip_id, args.stride
            )
            if len(sequence) < 10:
                counters["rejected"] += 1
                print(f"[{index}/{len(relevant)}] {label} {clip_id}: rejected ({len(sequence)} poses)")
                continue
            destination.parent.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(
                destination,
                features=sequence,
                label=np.asarray(label),
                split=np.asarray(split),
                clip_id=np.asarray(clip_id),
                source_frames=np.asarray(source_frames),
            )
            counters["written"] += 1
            bucket = counters["by_split"].setdefault(split, {})
            bucket[label] = bucket.get(label, 0) + 1
            if index % 10 == 0 or index == len(relevant):
                print(f"[{index}/{len(relevant)}] written={counters['written']} rejected={counters['rejected']}")
    finally:
        pose.close()
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "prepare_report.json").write_text(json.dumps(counters, indent=2), encoding="utf-8")
    print(json.dumps(counters, indent=2))


if __name__ == "__main__":
    main()
