"""Extract MediaPipe features from local Workout/Fitness bench press videos.

The selected OBS validation clip is deliberately held out so it can assess
cross-video behaviour after fine-tuning.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

from inference.app.services.pose import PoseService
from training.prepare_penn_mediapipe_bench_pull import media_pipe_features


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=Path(r"C:\Users\admin\Desktop\archive\bench press"))
    parser.add_argument("--output", type=Path, default=Path("artifacts/workout_bench_mediapipe"))
    parser.add_argument("--stride", type=int, default=2)
    parser.add_argument("--holdout", default="bench press_37.mp4")
    return parser.parse_args()


def extract_video(pose: PoseService, video: Path, stride: int) -> np.ndarray:
    cap = cv2.VideoCapture(str(video))
    features: list[np.ndarray] = []
    frame_no = 0
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            if frame_no % stride == 0:
                detection = pose.process(frame, draw=False)
                if detection.pose_detected:
                    features.append(media_pipe_features(detection.relevant_landmarks))
            frame_no += 1
    finally:
        cap.release()
    return np.stack(features).astype(np.float32) if features else np.empty((0, 39), dtype=np.float32)


def main() -> None:
    args = parse_args()
    videos = sorted(args.source.glob("*.mp4"))
    if not videos:
        raise SystemExit(f"No bench press MP4 files found in {args.source}")
    report = {"written": 0, "held_out": args.holdout, "rejected": []}
    pose = PoseService()
    try:
        for index, video in enumerate(videos, start=1):
            if video.name == args.holdout:
                continue
            output = args.output / "train" / "bench_press" / f"{video.stem}.npz"
            if output.exists():
                continue
            features = extract_video(pose, video, args.stride)
            if len(features) < 10:
                report["rejected"].append(video.name)
                continue
            output.parent.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(output, features=features, label=np.asarray("bench_press"), clip_id=np.asarray(video.stem))
            report["written"] += 1
            print(f"[{index}/{len(videos)}] {video.name}: {len(features)} poses")
    finally:
        pose.close()
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
