"""Evaluate the Workout/Fitness 22-exercise model by window and by video."""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

import joblib
import numpy as np
import tensorflow as tf
from sklearn.metrics import classification_report, confusion_matrix

SCRIPT_DIR = Path(__file__).resolve().parent
MODULE_ROOT = SCRIPT_DIR.parent
sys.path.insert(0, str(MODULE_ROOT))
sys.path.insert(0, str(MODULE_ROOT / "inference"))

from angle_features import FEATURE_COUNT  # noqa: E402
from train_workoutfitness_22ex import CLASSES, WINDOW_SIZE, load_split, scale  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate the video-disjoint Workout/Fitness model.")
    parser.add_argument("--sequence-dir", type=Path, default=MODULE_ROOT / "artifacts" / "workoutfitness_22ex")
    parser.add_argument("--artifact-dir", type=Path, default=MODULE_ROOT / "artifacts" / "workoutfitness_22ex_model")
    parser.add_argument("--model-path", type=Path, default=MODULE_ROOT / "models" / "workoutfitness_22ex_classifier.keras")
    parser.add_argument("--scaler-path", type=Path, default=None)
    parser.add_argument("--label-encoder-path", type=Path, default=None)
    parser.add_argument("--window-stride", type=int, default=15)
    parser.add_argument("--min-pose-frames", type=int, default=10)
    return parser.parse_args()


def write_matrix(path: Path, matrix: np.ndarray) -> None:
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["true\\predicted", *CLASSES])
        for label, row in zip(CLASSES, matrix):
            writer.writerow([label, *row.tolist()])


def main() -> None:
    args = parse_args()
    X, labels, video_ids, distribution, rejected = load_split(
        args.sequence_dir, "test", args.window_stride, args.min_pose_frames, None
    )
    scaler = joblib.load(args.scaler_path or args.artifact_dir / "feature_scaler.pkl")
    encoder = joblib.load(args.label_encoder_path or args.artifact_dir / "label_encoder.pkl")
    if list(encoder.classes_) != CLASSES:
        raise SystemExit("Model labels do not match the expected 22 PoseFit labels.")
    model = tf.keras.models.load_model(args.model_path)
    probabilities = model.predict(scale(scaler, X), verbose=0)
    y_true = encoder.transform(labels)
    y_pred = probabilities.argmax(axis=1)
    window_report = classification_report(y_true, y_pred, labels=range(len(CLASSES)), target_names=CLASSES, output_dict=True, zero_division=0)
    window_matrix = confusion_matrix(y_true, y_pred, labels=range(len(CLASSES)))

    per_video: dict[str, list[int]] = defaultdict(list)
    video_true: dict[str, int] = {}
    for index, video_id in enumerate(video_ids):
        per_video[video_id].append(index)
        video_true[video_id] = int(y_true[index])
    video_rows: list[dict[str, object]] = []
    video_y_true: list[int] = []
    video_y_pred: list[int] = []
    for video_id in sorted(per_video):
        indices = per_video[video_id]
        averaged = probabilities[indices].mean(axis=0)
        truth = video_true[video_id]
        predicted = int(averaged.argmax())
        video_y_true.append(truth)
        video_y_pred.append(predicted)
        video_rows.append({
            "video": video_id, "true_label": CLASSES[truth], "predicted_label": CLASSES[predicted],
            "correct": truth == predicted, "windows": len(indices), "confidence": round(float(averaged[predicted]), 5),
        })
    video_report = classification_report(video_y_true, video_y_pred, labels=range(len(CLASSES)), target_names=CLASSES, output_dict=True, zero_division=0)
    video_matrix = confusion_matrix(video_y_true, video_y_pred, labels=range(len(CLASSES)))
    args.artifact_dir.mkdir(parents=True, exist_ok=True)
    with (args.artifact_dir / "video_predictions.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(video_rows[0]))
        writer.writeheader()
        writer.writerows(video_rows)
    write_matrix(args.artifact_dir / "window_confusion_matrix.csv", window_matrix)
    write_matrix(args.artifact_dir / "video_confusion_matrix.csv", video_matrix)
    report = {
        "test_windows": len(y_true), "test_videos": len(video_rows), "window_accuracy": float((y_true == y_pred).mean()),
        "video_accuracy": float((np.asarray(video_y_true) == np.asarray(video_y_pred)).mean()),
        "windows_per_class": distribution, "rejected_test_videos": rejected,
        "window_classification_report": window_report, "video_classification_report": video_report,
    }
    (args.artifact_dir / "evaluation.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("test_windows", "test_videos", "window_accuracy", "video_accuracy")}, indent=2))
    print("Lowest video recalls:")
    recalls = sorted(((label, values["recall"], values["support"]) for label, values in video_report.items() if label in CLASSES), key=lambda item: item[1])
    for label, recall, support in recalls[:8]:
        print(f"  {label}: recall={recall:.3f} ({support} videos)")


if __name__ == "__main__":
    main()
