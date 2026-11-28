"""Extract MediaPipe sequences for the licence-aware automatic Core dataset.

The input manifest is produced by :mod:`build_core_dataset_manifest`.  This
script deliberately keeps the video as the split unit: windows from a clip can
never end up in both training and evaluation.  Multi-view clips are split by
participant; sources without participant identifiers retain their published
split when available and are otherwise split deterministically by video.

The script is resumable.  It never changes source videos and writes one NPZ
per source clip, so it is safe to interrupt a long extraction.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "inference"))

from angle_features import FEATURE_COUNT, extract_features  # noqa: E402
from app.services.pose import PoseService  # noqa: E402

SPLITS = ("train", "validation", "test")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Prepare pose sequences for PoseFit automatic Core recognition.")
    parser.add_argument("--manifest", type=Path, default=ROOT / "artifacts" / "core_automatic_dataset" / "manifest.csv")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "artifacts" / "core_automatic_pose")
    parser.add_argument("--sample-fps", type=float, default=10.0, help="Pose sampling rate; 10 is sufficient for live inference.")
    parser.add_argument("--max-videos", type=int, default=None, help="Cap used only for a smoke test.")
    parser.add_argument("--max-frames-per-video", type=int, default=None, help="Cap used only for a smoke test.")
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def stable_bucket(value: str) -> int:
    return int(hashlib.sha256(value.encode("utf-8")).hexdigest()[:8], 16) % 100


def multiview_subject(path: Path) -> str | None:
    # .../<exercise>/<quality>/<view>/subject_014_*.mp4
    stem_parts = path.stem.split("_")
    if len(stem_parts) >= 2 and stem_parts[0] == "subject" and stem_parts[1].isdigit():
        return stem_parts[1]
    return None


def mydeadlift_subject(path: Path) -> str | None:
    """Extract S01 from official names such as GB_S01_R01.mp4."""
    for part in path.stem.upper().split("_"):
        if len(part) == 3 and part.startswith("S") and part[1:].isdigit():
            return part
    return None


def assign_split(row: dict[str, str]) -> tuple[str, str]:
    """Return split and a grouping key used for auditability."""
    path = Path(row["path"])
    source = row["source"]
    if source == "multiview_7ex":
        subject = multiview_subject(path)
        if not subject:
            raise ValueError(f"Cannot infer participant from {path}")
        # Shared subject assignment across all four multi-view exercise labels.
        bucket = stable_bucket(f"multiview-subject:{subject}")
        return ("train" if bucket < 72 else "validation" if bucket < 88 else "test"), f"multiview-subject:{subject}"
    if source == "genai_mvs" and row.get("source_split") == "val":
        return "test", f"genai-video:{path.name}"
    if source == "free_exercise_db":
        # Two demonstrators are reference material only.  Do not let either
        # appear in evaluation, where they could inflate a score.
        return "train", f"free-db:{path.parent.name}:{path.name}"
    if source == "mydeadlift":
        subject = mydeadlift_subject(path)
        if subject is None:
            raise ValueError(f"Cannot infer MyDeadlift participant from {path}")
        # Keep S04/S07 as the source's held-out test participants. S06 is
        # validation, so each partition remains subject-disjoint.
        split = "test" if subject in {"S04", "S07"} else "validation" if subject == "S06" else "train"
        return split, f"mydeadlift-subject:{subject}"
    bucket = stable_bucket(f"{source}:{path}")
    return ("train" if bucket < 80 else "validation"), f"{source}-video:{path.name}"


def safe_name(row: dict[str, str]) -> str:
    digest = hashlib.sha1(row["path"].encode("utf-8")).hexdigest()[:12]
    return f"{row['source']}_{Path(row['path']).stem}_{digest}.npz"


def extract_video(path: Path, pose: PoseService, sample_fps: float, max_frames: int | None) -> tuple[np.ndarray, int, int, float]:
    capture = cv2.VideoCapture(str(path))
    source_fps = float(capture.get(cv2.CAP_PROP_FPS)) or sample_fps
    every = max(1, round(source_fps / sample_fps))
    seen = sampled = 0
    features: list[np.ndarray] = []
    try:
        while max_frames is None or seen < max_frames:
            ok, frame = capture.read()
            if not ok:
                break
            seen += 1
            if (seen - 1) % every:
                continue
            sampled += 1
            result = pose.process(frame, draw=False)
            if result.pose_detected:
                features.append(extract_features(result.relevant_landmarks, normalize=False))
    finally:
        capture.release()
    sequence = np.asarray(features, dtype=np.float32)
    if sequence.ndim != 2:
        sequence = np.empty((0, FEATURE_COUNT), dtype=np.float32)
    return sequence, seen, sampled, source_fps


def write_manifest(path: Path, rows: list[dict[str, object]]) -> None:
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    args = parse_args()
    if not args.manifest.is_file():
        raise SystemExit(f"Missing source manifest: {args.manifest}. Run build_core_dataset_manifest.py first.")
    with args.manifest.open(newline="", encoding="utf-8") as stream:
        source_rows = list(csv.DictReader(stream))
    source_rows = [row for row in source_rows if Path(row["path"]).is_file()]
    if not source_rows:
        raise SystemExit("No existing source videos in manifest.")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = args.output_dir / "manifest.csv"
    existing: list[dict[str, object]] = []
    known_paths: set[str] = set()
    if manifest_path.is_file() and not args.overwrite:
        with manifest_path.open(newline="", encoding="utf-8") as stream:
            existing = list(csv.DictReader(stream))
        known_paths = {str(row["path"]) for row in existing}

    pose = PoseService()
    completed = 0
    try:
        for row in source_rows:
            if args.max_videos is not None and completed >= args.max_videos:
                break
            if row["path"] in known_paths:
                continue
            split, group = assign_split(row)
            destination = args.output_dir / "sequences" / split / row["label"] / safe_name(row)
            destination.parent.mkdir(parents=True, exist_ok=True)
            sequence, frames_seen, frames_sampled, source_fps = extract_video(
                Path(row["path"]), pose, args.sample_fps, args.max_frames_per_video
            )
            np.savez_compressed(
                destination, features=sequence, exercise=row["label"], split=split,
                source=row["source"], license=row["license"], group=group, fps=source_fps,
            )
            record: dict[str, object] = {
                **row, "split": split, "group": group, "output": str(destination),
                "source_fps": source_fps, "frames_seen": frames_seen,
                "frames_sampled": frames_sampled, "pose_frames": len(sequence),
                "status": "OK" if len(sequence) else "NO_POSE",
            }
            existing.append(record)
            known_paths.add(row["path"])
            write_manifest(manifest_path, existing)
            completed += 1
            print(f"[{completed}] {row['label']} {row['source']} {split}: poses={len(sequence)}/{frames_sampled}", flush=True)
    finally:
        pose.close()
    write_manifest(manifest_path, existing)
    report = {
        "videos": len(existing),
        "by_label_split": {f"{label}:{split}": count for (label, split), count in sorted(Counter((str(r['label']), str(r['split'])) for r in existing).items())},
        "by_source": dict(sorted(Counter(str(r["source"]) for r in existing).items())),
        "split_unit": "participant for multiview; source-video otherwise",
        "warning": "GenAI and Free Exercise DB do not publish participant IDs; their evaluation is video-disjoint, not subject-disjoint.",
    }
    (args.output_dir / "summary.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
