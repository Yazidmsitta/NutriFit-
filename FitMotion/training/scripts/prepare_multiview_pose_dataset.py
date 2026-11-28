"""Extract inference-compatible pose features from the multi-view video dataset.

Only the unambiguous labels are selected: squat, push_up and bicep_curl.
Videos are split by *subject*, never by frame, so evaluation remains
person-independent.  Each generated ``.npz`` contains a sequence of 140-D
features plus the exercise and good/bad quality labels; the source videos are
never modified.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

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
    "squat": "squat",
    "push_up": "push_up",
    "bicep_curl": "barbell_biceps_curl",
}
SPLIT_NAMES = ("train", "validation", "test")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Prepare pose features from multi-view fitness videos.")
    parser.add_argument("--dataset-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=MODULE_ROOT / "artifacts" / "multiview_3ex")
    parser.add_argument("--max-videos", type=int, default=None, help="Optional cap for a smoke run.")
    parser.add_argument("--max-frames-per-video", type=int, default=None, help="Optional cap for a smoke run.")
    parser.add_argument("--source-exercise", choices=sorted(SOURCE_TO_LABEL), action="append")
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def discover_videos(exercise_root: Path) -> List[Dict[str, str]]:
    records: List[Dict[str, str]] = []
    for source, label in SOURCE_TO_LABEL.items():
        for quality in ("good", "bad"):
            for view in ("front", "side", "diagonal"):
                for path in sorted((exercise_root / source / quality / view).glob("*.mp4")):
                    parts = path.stem.split("_")
                    if len(parts) < 2 or parts[0] != "subject":
                        continue
                    records.append(
                        {
                            "path": str(path),
                            "subject": parts[1],
                            "source_exercise": source,
                            "exercise": label,
                            "quality": quality,
                            "view": view,
                        }
                    )
    return records


def subject_splits(records: Iterable[Dict[str, str]]) -> Dict[str, str]:
    """Assign subjects deterministically: 72% train, 16% validation, 12% test."""
    subjects = sorted({record["subject"] for record in records})
    train_end = round(len(subjects) * 0.72)
    validation_end = train_end + round(len(subjects) * 0.16)
    splits: Dict[str, str] = {}
    for subject in subjects[:train_end]:
        splits[subject] = "train"
    for subject in subjects[train_end:validation_end]:
        splits[subject] = "validation"
    for subject in subjects[validation_end:]:
        splits[subject] = "test"
    return splits


def output_path(output_dir: Path, record: Dict[str, str], split: str) -> Path:
    name = f"subject_{record['subject']}_{record['source_exercise']}_{record['quality']}_{record['view']}.npz"
    return output_dir / "sequences" / split / record["exercise"] / name


def extract_video(
    path: Path, pose: PoseService, max_frames: int | None
) -> Tuple[np.ndarray, int, int, float]:
    capture = cv2.VideoCapture(str(path))
    fps = float(capture.get(cv2.CAP_PROP_FPS)) or 0.0
    features: List[np.ndarray] = []
    frames_seen = 0
    try:
        while max_frames is None or frames_seen < max_frames:
            ok, frame = capture.read()
            if not ok:
                break
            frames_seen += 1
            detection = pose.process(frame, draw=False)
            if not detection.pose_detected:
                continue
            features.append(extract_features(detection.relevant_landmarks, normalize=False))
    finally:
        capture.release()
    sequence = np.asarray(features, dtype=np.float32)
    if sequence.ndim != 2:
        sequence = np.empty((0, FEATURE_COUNT), dtype=np.float32)
    return sequence, frames_seen, len(features), fps


def write_manifest(path: Path, rows: List[Dict[str, object]]) -> None:
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    args = parse_args()
    exercise_root = args.dataset_root / "Dataset Exercise-wise"
    if not exercise_root.is_dir():
        raise SystemExit(f"Missing Dataset Exercise-wise directory: {exercise_root}")
    records = discover_videos(exercise_root)
    if args.source_exercise:
        records = [record for record in records if record["source_exercise"] in args.source_exercise]
    if not records:
        raise SystemExit("No compatible videos found.")
    subject_to_split = subject_splits(records)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "subject_splits.json").write_text(
        json.dumps(subject_to_split, indent=2), encoding="utf-8"
    )
    pose = PoseService()
    manifest_path = args.output_dir / "manifest.csv"
    manifest: List[Dict[str, object]] = []
    if manifest_path.exists():
        with manifest_path.open(newline="", encoding="utf-8") as stream:
            manifest.extend(csv.DictReader(stream))
    processed = 0
    try:
        for record in records:
            if args.max_videos is not None and processed >= args.max_videos:
                break
            split = subject_to_split[record["subject"]]
            destination = output_path(args.output_dir, record, split)
            if destination.exists() and not args.overwrite:
                continue
            destination.parent.mkdir(parents=True, exist_ok=True)
            sequence, frames_seen, pose_frames, fps = extract_video(
                Path(record["path"]), pose, args.max_frames_per_video
            )
            np.savez_compressed(
                destination,
                features=sequence,
                exercise=record["exercise"],
                quality=record["quality"],
                subject=record["subject"],
                view=record["view"],
                fps=fps,
            )
            manifest.append(
                {
                    **record,
                    "split": split,
                    "output": str(destination),
                    "fps": fps,
                    "frames_seen": frames_seen,
                    "pose_frames": pose_frames,
                    "status": "OK" if pose_frames else "NO_POSE",
                }
            )
            # Persist progress after every video: a multi-hour extraction can
            # safely be stopped and resumed without losing completed samples.
            write_manifest(manifest_path, manifest)
            processed += 1
            print(
                f"[{processed}] {record['exercise']} {record['quality']} {record['view']} "
                f"subject={record['subject']} poses={pose_frames}/{frames_seen}",
                flush=True,
            )
    finally:
        pose.close()

    write_manifest(manifest_path, manifest)
    summary: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for row in manifest:
        summary[str(row["split"])][str(row["exercise"])] += 1
    (args.output_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Prepared {len(manifest)} videos in {args.output_dir}")


if __name__ == "__main__":
    main()
