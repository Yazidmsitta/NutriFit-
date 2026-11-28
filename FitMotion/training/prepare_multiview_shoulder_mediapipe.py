"""Create MediaPipe shoulder-press negatives for pull-up disambiguation.

The source split is subject-disjoint.  Shoulder press is deliberately encoded
as ``other`` because this data trains the pull-up specialist to refuse the
most common visual confusion, rather than creating a competing classifier.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import cv2
import numpy as np

from inference.app.services.pose import PoseService
from training.prepare_penn_mediapipe_bench_pull import media_pipe_features


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, default=Path("artifacts/core_automatic_pose/manifest.csv"))
    parser.add_argument("--output", type=Path, default=Path("artifacts/multiview_shoulder_mediapipe"))
    parser.add_argument("--stride", type=int, default=3)
    return parser.parse_args()


def valid(path: Path) -> bool:
    try:
        with np.load(path) as item:
            return np.asarray(item["features"]).shape[1] == 39
    except Exception:
        return False


def extract(pose: PoseService, source: Path, stride: int) -> np.ndarray:
    cap = cv2.VideoCapture(str(source)); features: list[np.ndarray] = []; frame_index = 0
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            if frame_index % stride == 0:
                detected = pose.process(frame, draw=False)
                if detected.pose_detected:
                    features.append(media_pipe_features(detected.relevant_landmarks))
            frame_index += 1
    finally:
        cap.release()
    return np.stack(features).astype(np.float32) if features else np.empty((0, 39), dtype=np.float32)


def main() -> None:
    args = parse_args()
    if not args.manifest.exists():
        raise SystemExit(f"Manifest not found: {args.manifest}")
    with args.manifest.open(encoding="utf-8-sig", newline="") as handle:
        rows = [row for row in csv.DictReader(handle) if row.get("label") == "shoulder_press" and row.get("status") == "OK"]
    if not rows:
        raise SystemExit("No usable shoulder_press entries were found in the manifest.")
    report = {"written": 0, "skipped": 0, "rejected": 0, "splits": {}}
    pose = PoseService()
    try:
        for index, row in enumerate(rows, start=1):
            split = row["split"]
            source = Path(row["path"])
            output = args.output / split / "other" / f"{Path(row['output']).stem}.npz"
            if output.exists() and valid(output):
                report["skipped"] += 1
                continue
            if output.exists():
                output.unlink()
            sequence = extract(pose, source, args.stride)
            if len(sequence) < 10:
                report["rejected"] += 1
                continue
            output.parent.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(output, features=sequence, label=np.asarray("other"), clip_id=np.asarray(source.stem))
            report["written"] += 1
            report["splits"][split] = report["splits"].get(split, 0) + 1
            if index % 10 == 0 or index == len(rows):
                print(f"[{index}/{len(rows)}] written={report['written']} rejected={report['rejected']}")
    finally:
        pose.close()
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
