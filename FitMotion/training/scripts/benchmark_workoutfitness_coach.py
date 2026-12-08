"""Automated replay benchmark for PoseFit guided coaching.

This verifies the production pose, repetition-counter and feedback services on
held-out Workout/Fitness videos.  Source clips do not contain ground-truth rep
counts, so a detected count is a pipeline-health signal, not a claim of
counting accuracy.  Results identify exactly which exercises need targeted
rule review without changing the active API, model, or source videos.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import cv2

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "inference"))

from app.services.form_feedback import FormFeedbackService  # noqa: E402
from app.services.pose import PoseService  # noqa: E402
from app.services.rep_counter import RepCounter  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Replay held-out videos through the PoseFit guided coach.")
    parser.add_argument("--manifest", type=Path, default=ROOT / "artifacts" / "workoutfitness_22ex" / "manifest.csv")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "artifacts" / "workoutfitness_coach_benchmark")
    parser.add_argument("--videos-per-exercise", type=int, default=2)
    parser.add_argument("--sample-fps", type=float, default=10.0)
    parser.add_argument("--max-frames-per-video", type=int, default=None)
    parser.add_argument("--exercise", action="append", help="Optional exercise id; repeat to run a small benchmark batch.")
    return parser.parse_args()


def read_rows(path: Path, maximum: int, exercises: set[str] | None) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as stream:
        rows = [row for row in csv.DictReader(stream) if row["split"] == "test" and row["status"] == "OK"]
    grouped: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        grouped[row["exercise"]].append(row)
    selected: list[dict[str, str]] = []
    for exercise, candidates in sorted(grouped.items()):
        if exercises is not None and exercise not in exercises:
            continue
        # Prefer clips with the most usable pose frames; this tests coaching
        # rules rather than failures caused by a subject leaving the frame.
        candidates.sort(key=lambda row: int(row["pose_frames"]), reverse=True)
        selected.extend(candidates[:maximum])
    return selected


def replay(path: Path, exercise: str, pose: PoseService, sample_fps: float, max_frames: int | None) -> dict[str, object]:
    capture = cv2.VideoCapture(str(path))
    fps = float(capture.get(cv2.CAP_PROP_FPS)) or 0.0
    stride = max(1, round(fps / sample_fps)) if sample_fps > 0 and fps > sample_fps else 1
    counter = RepCounter()
    feedback_service = FormFeedbackService()
    frames_seen = processed = pose_frames = feedback_frames = 0
    errors: Counter[str] = Counter()
    feedback: Counter[str] = Counter()
    start = time.perf_counter()
    try:
        while max_frames is None or frames_seen < max_frames:
            ok, frame = capture.read()
            if not ok:
                break
            frames_seen += 1
            if (frames_seen - 1) % stride:
                continue
            processed += 1
            detection = pose.process(frame, draw=False)
            if not detection.pose_detected:
                continue
            pose_frames += 1
            rep = counter.update(exercise, detection.pixel_landmarks)
            form = feedback_service.evaluate(exercise, detection.pixel_landmarks, stage=rep.stage)
            feedback_frames += 1
            errors.update(form.errors)
            feedback.update(form.feedback)
    finally:
        capture.release()
    elapsed = time.perf_counter() - start
    coverage = pose_frames / processed if processed else 0.0
    reps = counter._states[exercise].total_reps
    status = "PASS" if coverage >= 0.80 and feedback_frames else "REVIEW"
    if coverage < 0.50:
        status = "NO_POSE"
    return {
        "source_video": str(path), "exercise": exercise, "status": status,
        "source_fps": round(fps, 3), "frames_seen": frames_seen, "processed_frames": processed,
        "pose_frames": pose_frames, "pose_coverage": round(coverage, 4), "reps_detected": reps,
        "seconds": round(elapsed, 3), "ms_per_processed_frame": round((elapsed / processed * 1000) if processed else 0, 2),
        "top_errors": " | ".join(f"{text} ({count})" for text, count in errors.most_common(3)),
        "top_feedback": " | ".join(f"{text} ({count})" for text, count in feedback.most_common(3)),
    }


def main() -> None:
    args = parse_args()
    rows = read_rows(args.manifest, args.videos_per_exercise, set(args.exercise) if args.exercise else None)
    if not rows:
        raise SystemExit("No successful test videos found in manifest.")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    pose = PoseService()
    results: list[dict[str, object]] = []
    try:
        for index, row in enumerate(rows, start=1):
            result = replay(Path(row["path"]), row["exercise"], pose, args.sample_fps, args.max_frames_per_video)
            results.append(result)
            print(f"[{index}/{len(rows)}] {result['exercise']} {result['status']} pose={result['pose_coverage']:.0%} reps={result['reps_detected']}", flush=True)
    finally:
        pose.close()
    fields = list(results[0])
    with (args.output_dir / "video_results.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(results)
    by_exercise: dict[str, list[dict[str, object]]] = defaultdict(list)
    for result in results:
        by_exercise[str(result["exercise"])].append(result)
    summary = {
        exercise: {
            "videos": len(group),
            "status": "PASS" if all(row["status"] == "PASS" for row in group) else "REVIEW",
            "mean_pose_coverage": round(sum(float(row["pose_coverage"]) for row in group) / len(group), 4),
            "reps_detected": sum(int(row["reps_detected"]) for row in group),
        }
        for exercise, group in sorted(by_exercise.items())
    }
    (args.output_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Saved {len(results)} video results to {args.output_dir}")


if __name__ == "__main__":
    main()
