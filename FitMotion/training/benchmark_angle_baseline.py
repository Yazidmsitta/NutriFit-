"""Test whether view-invariant joint angles separate the three exercises."""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import confusion_matrix

CLASSES = ["barbell_biceps_curl", "push_up", "squat"]
WINDOW_SIZE = 45


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate an angle-only, person-independent baseline.")
    parser.add_argument("--sequence-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("artifacts/angle_baseline.json"))
    return parser.parse_args()


def summary_features(window: np.ndarray) -> np.ndarray:
    angles = window[:, -8:]
    return np.concatenate([
        angles.mean(axis=0), angles.std(axis=0), angles.min(axis=0), angles.max(axis=0),
        angles[-1] - angles[0],
    ]).astype(np.float32)


def load_split(root: Path, split: str) -> Tuple[np.ndarray, np.ndarray, List[Dict[str, str]]]:
    X: List[np.ndarray] = []
    y: List[int] = []
    meta: List[Dict[str, str]] = []
    for class_index, label in enumerate(CLASSES):
        for path in sorted((root / "sequences" / split / label).glob("*.npz")):
            data = np.load(path)
            sequence = data["features"].astype(np.float32)
            item = {"subject": str(data["subject"].item()), "view": str(data["view"].item()), "exercise": label}
            for start in range(0, len(sequence) - WINDOW_SIZE + 1, 15):
                X.append(summary_features(sequence[start : start + WINDOW_SIZE]))
                y.append(class_index)
                meta.append(item)
    return np.stack(X), np.asarray(y), meta


def grouped_accuracy(meta: List[Dict[str, str]], truth: np.ndarray, predicted: np.ndarray, field: str) -> Dict[str, float]:
    groups: Dict[str, List[int]] = defaultdict(list)
    for index, item in enumerate(meta):
        groups[item[field]].append(index)
    return {key: round(float((truth[indices] == predicted[indices]).mean()), 4) for key, indices in sorted(groups.items())}


def main() -> None:
    args = parse_args()
    X_train, y_train, _ = load_split(args.sequence_dir, "train")
    X_test, y_test, meta = load_split(args.sequence_dir, "test")
    model = RandomForestClassifier(n_estimators=300, min_samples_leaf=2, random_state=42, n_jobs=-1, class_weight="balanced")
    model.fit(X_train, y_train)
    predicted = model.predict(X_test)
    report = {
        "test_accuracy": round(float((predicted == y_test).mean()), 4),
        "confusion_matrix": confusion_matrix(y_test, predicted, labels=range(len(CLASSES))).tolist(),
        "by_exercise": grouped_accuracy(meta, y_test, predicted, "exercise"),
        "by_view": grouped_accuracy(meta, y_test, predicted, "view"),
        "by_subject": grouped_accuracy(meta, y_test, predicted, "subject"),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
