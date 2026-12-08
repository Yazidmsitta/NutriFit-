"""Convert the Workout/Fitness Video dataset to PoseFit landmark sequences.

The source data is organized as one directory per exercise and carries no
subject identifier.  Splits are therefore assigned at the *video* level (never
at the frame/window level) and the resulting metadata records this limitation.
Raw source videos are only read; all generated files live in ``artifacts``.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

import cv2
import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
TRAINING_DIR = SCRIPT_DIR.parent
MODULE_ROOT = TRAINING_DIR.parent
sys.path.insert(0, str(MODULE_ROOT))
sys.path.insert(0, str(MODULE_ROOT / "inference"))

from angle_features import FEATURE_COUNT, extract_features  # noqa: E402
from app.services.pose import PoseService  # noqa: E402


SOURCE_TO_LABEL = {
    "barbell biceps curl": "barbell_biceps_curl",
    "bench press": "bench_press",
    "chest fly machine": "chest_fly_machine",
    "deadlift": "deadlift",
    "decline bench press": "decline_bench_press",
    "hammer curl": "hammer_curl",
    "hip thrust": "hip_thrust",
    "incline bench press": "incline_bench_press",
    "lat pulldown": "lat_pulldown",
    "lateral raise": "lateral_raise",
    "leg extension": "leg_extension",
    "leg raises": "leg_raises",
    "plank": "plank",
    "pull up": "pull_up",
    "push-up": "push_up",
    "romanian deadlift": "romanian_deadlift",
    "russian twist": "russian_twist",
    "shoulder press": "shoulder_press",
    "squat": "squat",
    "t bar row": "t_bar_row",
    "tricep dips": "tricep_dips",
    "tricep pushdown": "tricep_pushdown",
}
VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Extract PoseFit features from Workout/Fitness Video clips.")
    parser.add_argument("--dataset-root", required=True, type=Path)
    parser.add_argument("--output-dir", type=Path, default=MODULE_ROOT / "artifacts" / "workoutfitness_22ex")
    parser.add_argument("--sample-fps", type=float, default=10.0, help="Maximum processed frames per second (0 = every frame).")
    parser.add_argument("--max-frames-per-video", type=int, default=None)
    parser.add_argument("--max-videos-per-class", type=int, default=None, help="Use 1 for a quick end-to-end smoke test.")
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def canonical(name: str) -> str:
    return " ".join(name.replace("_", " ").replace("-", "-").casefold().split())


def discover_videos(dataset_root: Path, max_per_class: int | None) -> list[dict[str, str]]:
    records: list[dict[str, str]] = []
    discovered = {canonical(path.name): path for path in dataset_root.iterdir() if path.is_dir()}
    missing = sorted(set(SOURCE_TO_LABEL) - set(discovered))
    if missing:
        raise SystemExit(f"Missing expected source directories: {', '.join(missing)}")

    for source_name, label in SOURCE_TO_LABEL.items():
        paths = sorted(
            path for path in discovered[source_name].iterdir()
            if path.is_file() and path.suffix.casefold() in VIDEO_EXTENSIONS
        )
        if max_per_class is not None:
            paths = paths[:max_per_class]
        records.extend(
            {"path": str(path), "source_class": source_name, "exercise": label}
            for path in paths
        )
    return records


def video_splits(records: list[dict[str, str]]) -> dict[str, str]:
    """Deterministic stratification by source video, preserving every class."""
    by_label: dict[str, list[dict[str, str]]] = defaultdict(list)
    for record in records:
        by_label[record["exercise"]].append(record)
    assigned: dict[str, str] = {}
    for label, grouped in by_label.items():
        grouped = sorted(grouped, key=lambda row: row["path"])
        random.Random(f"posefit-2026-{label}").shuffle(grouped)
        count = len(grouped)
        test_count = max(1, round(count * 0.15)) if count >= 7 else 0
        validation_count = max(1, round(count * 0.15)) if count - test_count >= 6 else 0
        for index, row in enumerate(grouped):
            assigned[row["path"]] = (
                "test" if index < test_count else "validation" if index < test_count + validation_count else "train"
            )
    return assigned


def extract_video(path: Path, pose: PoseService, sample_fps: float, max_frames: int | None) -> tuple[np.ndarray, int, int, float]:
    capture = cv2.VideoCapture(str(path))
    fps = float(capture.get(cv2.CAP_PROP_FPS)) or 0.0
    stride = max(1, round(fps / sample_fps)) if sample_fps > 0 and fps > sample_fps else 1
    features: list[np.ndarray] = []
    frames_seen = 0
    try:
        while max_frames is None or frames_seen < max_frames:
            ok, frame = capture.read()
            if not ok:
                break
            frames_seen += 1
            if (frames_seen - 1) % stride:
                continue
            detection = pose.process(frame, draw=False)
            if detection.pose_detected:
                features.append(extract_features(detection.relevant_landmarks, normalize=False))
    finally:
        capture.release()
    sequence = np.asarray(features, dtype=np.float32)
    if sequence.ndim != 2:
        sequence = np.empty((0, FEATURE_COUNT), dtype=np.float32)
    return sequence, frames_seen, len(features), fps


def load_manifest(path: Path) -> dict[str, dict[str, str]]:
    if not path.exists():
        return {}
    with path.open(newline="", encoding="utf-8") as stream:
        return {row["path"]: row for row in csv.DictReader(stream)}


def save_manifest(path: Path, rows: dict[str, dict[str, Any]]) -> None:
    fields = ["path", "source_class", "exercise", "split", "output", "fps", "frames_seen", "pose_frames", "status"]
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows[key] for key in sorted(rows))


def main() -> None:
    args = parse_args()
    if not args.dataset_root.is_dir():
        raise SystemExit(f"Dataset directory not found: {args.dataset_root}")
    records = discover_videos(args.dataset_root, args.max_videos_per_class)
    if not records:
        raise SystemExit("No supported video files found.")
    splits = video_splits(records)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = args.output_dir / "manifest.csv"
    manifest = load_manifest(manifest_path)
    pose = PoseService()
    processed = 0
    try:
        for record in records:
            split = splits[record["path"]]
            source_path = Path(record["path"])
            destination = args.output_dir / "sequences" / split / record["exercise"] / f"{source_path.stem}.npz"
            previous = manifest.get(record["path"])
            if destination.exists() and previous and previous.get("status") == "OK" and not args.overwrite:
                continue
            destination.parent.mkdir(parents=True, exist_ok=True)
            sequence, frames_seen, pose_frames, fps = extract_video(source_path, pose, args.sample_fps, args.max_frames_per_video)
            np.savez_compressed(destination, features=sequence, exercise=record["exercise"], source_class=record["source_class"], fps=fps)
            manifest[record["path"]] = {
                **record, "split": split, "output": str(destination), "fps": fps,
                "frames_seen": frames_seen, "pose_frames": pose_frames,
                "status": "OK" if pose_frames else "NO_POSE",
            }
            save_manifest(manifest_path, manifest)
            processed += 1
            print(f"[{processed}/{len(records)}] {record['exercise']} {split}: poses={pose_frames}/{frames_seen}", flush=True)
    finally:
        pose.close()

    summary: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for row in manifest.values():
        summary[str(row["split"])][str(row["exercise"])] += 1
    (args.output_dir / "summary.json").write_text(json.dumps({"split_unit": "video", "sample_fps": args.sample_fps, "videos": summary}, indent=2), encoding="utf-8")
    print(f"Prepared {processed} videos; manifest: {manifest_path}")


if __name__ == "__main__":
    main()
