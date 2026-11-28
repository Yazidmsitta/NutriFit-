"""Detailed person-independent evaluation for the multi-view 3-exercise model."""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Tuple

import joblib
import numpy as np
from tensorflow.keras.models import load_model

SCRIPT_DIR = Path(__file__).resolve().parent
MODULE_ROOT = SCRIPT_DIR.parent
sys.path.insert(0, str(MODULE_ROOT / "inference"))

from angle_features import FEATURE_COUNT  # noqa: E402

WINDOW_SIZE = 45


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate the multiview 3-exercise model by subject, view and quality.")
    parser.add_argument("--sequence-dir", type=Path, required=True)
    parser.add_argument("--model-path", type=Path, required=True)
    parser.add_argument("--scaler-path", type=Path, required=True)
    parser.add_argument("--label-encoder-path", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=MODULE_ROOT / "artifacts" / "multiview_3ex_model" / "evaluation.json")
    return parser.parse_args()


def load_test_windows(sequence_dir: Path, classes: List[str]) -> Tuple[np.ndarray, np.ndarray, List[Dict[str, str]]]:
    windows: List[np.ndarray] = []
    labels: List[int] = []
    metadata: List[Dict[str, str]] = []
    for index, label in enumerate(classes):
        for path in sorted((sequence_dir / "sequences" / "test" / label).glob("*.npz")):
            data = np.load(path)
            features = data["features"].astype(np.float32)
            meta = {
                "video": path.name,
                "subject": str(data["subject"].item()),
                "exercise": label,
                "quality": str(data["quality"].item()),
                "view": str(data["view"].item()),
            }
            for start in range(0, len(features) - WINDOW_SIZE + 1, 15):
                windows.append(features[start : start + WINDOW_SIZE])
                labels.append(index)
                metadata.append(meta)
    return np.stack(windows), np.asarray(labels), metadata


def accuracy(indices: List[int], truth: np.ndarray, predicted: np.ndarray) -> Dict[str, object]:
    total = len(indices)
    correct = sum(int(truth[index] == predicted[index]) for index in indices)
    return {"samples": total, "accuracy": round(correct / total, 4) if total else None}


def grouped_report(metadata: List[Dict[str, str]], truth: np.ndarray, predicted: np.ndarray, field: str) -> Dict[str, Dict[str, object]]:
    groups: Dict[str, List[int]] = defaultdict(list)
    for index, item in enumerate(metadata):
        groups[item[field]].append(index)
    return {group: accuracy(indices, truth, predicted) for group, indices in sorted(groups.items())}


def main() -> None:
    args = parse_args()
    encoder = joblib.load(args.label_encoder_path)
    classes = [str(label) for label in encoder.classes_]
    windows, truth, metadata = load_test_windows(args.sequence_dir, classes)
    scaler = joblib.load(args.scaler_path)
    scaled = scaler.transform(windows.reshape(-1, FEATURE_COUNT)).reshape(-1, WINDOW_SIZE, FEATURE_COUNT)
    model = load_model(args.model_path, compile=False)
    probabilities = model.predict(scaled, batch_size=64, verbose=0)
    predicted = np.argmax(probabilities, axis=1)
    confusion = [[int(((truth == row) & (predicted == column)).sum()) for column in range(len(classes))] for row in range(len(classes))]
    video_indices: Dict[str, List[int]] = defaultdict(list)
    for index, item in enumerate(metadata):
        video_indices[item["video"]].append(index)
    videos: List[Dict[str, object]] = []
    for video, indices in sorted(video_indices.items()):
        mean_probability = probabilities[indices].mean(axis=0)
        truth_index = int(truth[indices[0]])
        predicted_index = int(np.argmax(mean_probability))
        videos.append(
            {
                **metadata[indices[0]],
                "windows": len(indices),
                "predicted_exercise": classes[predicted_index],
                "confidence": round(float(mean_probability[predicted_index]), 4),
                "correct": predicted_index == truth_index,
            }
        )
    report = {
        "classes": classes,
        "window_accuracy": round(float((truth == predicted).mean()), 4),
        "window_count": len(windows),
        "confusion_matrix": confusion,
        "by_exercise": grouped_report(metadata, truth, predicted, "exercise"),
        "by_quality": grouped_report(metadata, truth, predicted, "quality"),
        "by_view": grouped_report(metadata, truth, predicted, "view"),
        "by_subject": grouped_report(metadata, truth, predicted, "subject"),
        "video_accuracy": round(sum(bool(video["correct"]) for video in videos) / len(videos), 4),
        "videos": videos,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
