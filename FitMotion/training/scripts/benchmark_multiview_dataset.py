"""Benchmark PoseFit on the compatible subset of the multi-view video dataset.

The source dataset contains only three labels that map unambiguously to the
current 22-class PoseFit model: squat, push_up and bicep_curl.  This script
uses one or more subjects for every quality/view combination and records the
first stable prediction, final prediction, confidence and posture-feedback
rate.  It never changes the source videos.
"""
from __future__ import annotations

import argparse
import csv
import json
import time
import warnings
from collections import Counter
from pathlib import Path
from typing import Dict, Iterable, List, Optional

import cv2

# MediaPipe's protobuf dependency emits this deprecation warning once per
# processed frame on some Windows installs, which would distort the benchmark.
warnings.filterwarnings("ignore", category=UserWarning, module=r"google\.protobuf")

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
MODULE_ROOT = PROJECT_ROOT.parent

import sys

sys.path.insert(0, str(MODULE_ROOT))
sys.path.insert(0, str(MODULE_ROOT / "inference"))

from app.core.config import get_settings  # noqa: E402
from app.services.classifier import ExerciseClassifier  # noqa: E402
from app.services.form_feedback import FormFeedbackService  # noqa: E402
from app.services.pose import PoseService  # noqa: E402
from app.services.rep_counter import RepCounter  # noqa: E402

SOURCE_TO_POSEFIT = {
    "squat": "squat",
    "push_up": "push_up",
    "bicep_curl": "barbell_biceps_curl",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Benchmark PoseFit on multi-view videos.")
    parser.add_argument("--dataset-root", type=Path, required=True)
    parser.add_argument("--subjects-per-combination", type=int, default=1)
    parser.add_argument("--max-frames", type=int, default=360)
    parser.add_argument("--limit-videos", type=int, default=None, help="Optional cap for a quick smoke benchmark.")
    parser.add_argument("--output-dir", type=Path, default=MODULE_ROOT / "artifacts")
    return parser.parse_args()


def video_paths(root: Path, source_exercise: str, count: int) -> Iterable[Path]:
    for quality in ("good", "bad"):
        for view in ("front", "side", "diagonal"):
            directory = root / source_exercise / quality / view
            yield from sorted(directory.glob("*.mp4"))[:count]


def metadata_from_path(path: Path, root: Path) -> Dict[str, str]:
    relative = path.relative_to(root)
    source_exercise, quality, view = relative.parts[:3]
    subject = path.stem.split("_")[1] if path.stem.startswith("subject_") else "unknown"
    return {
        "source_exercise": source_exercise,
        "expected_exercise": SOURCE_TO_POSEFIT[source_exercise],
        "quality": quality,
        "view": view,
        "subject": subject,
        "video": str(path),
    }


def benchmark_video(
    path: Path,
    root: Path,
    classifier: ExerciseClassifier,
    feedback_service: FormFeedbackService,
    max_frames: int,
) -> Dict[str, object]:
    row: Dict[str, object] = metadata_from_path(path, root)
    expected = str(row["expected_exercise"])
    capture = cv2.VideoCapture(str(path))
    fps = float(capture.get(cv2.CAP_PROP_FPS)) or 0.0
    pose_service = PoseService()
    rep_counter = RepCounter()
    state = classifier.create_state()
    frames_seen = poses_seen = feedback_frames = 0
    feedback_errors: Counter[str] = Counter()
    first_ready_s: Optional[float] = None
    first_stable_s: Optional[float] = None
    first_target_stable_s: Optional[float] = None
    final_exercise: Optional[str] = None
    final_confidence = 0.0
    started = time.perf_counter()
    try:
        while frames_seen < max_frames:
            ok, frame = capture.read()
            if not ok:
                break
            frame_index = frames_seen
            frames_seen += 1
            pose = pose_service.process(frame, draw=False)
            if not pose.pose_detected:
                continue
            poses_seen += 1
            prediction = classifier.predict(pose.relevant_landmarks, state=state)
            if prediction.ready and first_ready_s is None:
                first_ready_s = frame_index / fps if fps else None
            if prediction.ready and prediction.stable_prediction and first_stable_s is None:
                first_stable_s = frame_index / fps if fps else None
            if (
                prediction.ready
                and prediction.stable_prediction
                and prediction.exercise == expected
                and first_target_stable_s is None
            ):
                first_target_stable_s = frame_index / fps if fps else None
            if prediction.exercise:
                final_exercise = prediction.exercise
                final_confidence = prediction.confidence
            rep_result = rep_counter.update(expected, pose.pixel_landmarks)
            form_result = feedback_service.evaluate(expected, pose.pixel_landmarks, rep_result.stage)
            feedback_frames += int(bool(form_result.errors))
            feedback_errors.update(form_result.errors)
    finally:
        capture.release()
        pose_service.close()

    row.update(
        {
            "fps": round(fps, 2),
            "frames_seen": frames_seen,
            "poses_seen": poses_seen,
            "pose_detection_rate": round(poses_seen / frames_seen, 4) if frames_seen else 0.0,
            "first_ready_seconds": first_ready_s,
            "first_stable_seconds": first_stable_s,
            "first_target_stable_seconds": first_target_stable_s,
            "final_exercise": final_exercise,
            "final_confidence": round(final_confidence, 4),
            "final_prediction_correct": final_exercise == expected,
            "feedback_frame_rate": round(feedback_frames / poses_seen, 4) if poses_seen else 0.0,
            "feedback_errors": dict(feedback_errors),
            "processing_seconds": round(time.perf_counter() - started, 2),
        }
    )
    return row


def main() -> None:
    args = parse_args()
    dataset_root = args.dataset_root / "Dataset Exercise-wise"
    if not dataset_root.is_dir():
        raise SystemExit(f"Missing Dataset Exercise-wise directory: {dataset_root}")
    settings = get_settings()
    classifier = ExerciseClassifier(
        model_path=settings.model_path,
        scaler_path=settings.scaler_path,
        label_encoder_path=settings.label_encoder_path,
    )
    if not classifier.is_ready:
        raise SystemExit(f"Classifier could not load: {classifier.load_error}")
    feedback_service = FormFeedbackService()
    paths = [
        path
        for source_exercise in SOURCE_TO_POSEFIT
        for path in video_paths(dataset_root, source_exercise, args.subjects_per_combination)
    ]
    if args.limit_videos is not None:
        paths = paths[:args.limit_videos]
    rows: List[Dict[str, object]] = []
    for index, path in enumerate(paths, start=1):
        print(f"[{index}/{len(paths)}] {path.name}", flush=True)
        rows.append(benchmark_video(path, dataset_root, classifier, feedback_service, args.max_frames))

    args.output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = args.output_dir / "multiview_posefit_benchmark.csv"
    json_path = args.output_dir / "multiview_posefit_benchmark.json"
    columns = list(rows[0].keys()) if rows else []
    with csv_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    json_path.write_text(json.dumps(rows, indent=2), encoding="utf-8")
    correct = sum(bool(row["final_prediction_correct"]) for row in rows)
    print(f"Completed {len(rows)} videos; final-label accuracy: {correct}/{len(rows)}")
    print(f"Wrote {csv_path} and {json_path}")


if __name__ == "__main__":
    main()
