"""Train a person-independent three-exercise PoseFit model from extracted videos.

Input files are produced by ``scripts/prepare_multiview_pose_dataset.py``.
The folder split is already subject-disjoint, so this trainer never performs a
random frame/window split that could leak a participant into evaluation.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Dict, List, Tuple

import joblib
import numpy as np
import tensorflow as tf
from sklearn.preprocessing import LabelEncoder, StandardScaler
from tensorflow.keras.callbacks import BackupAndRestore, EarlyStopping, ModelCheckpoint
from tensorflow.keras.layers import BatchNormalization, Bidirectional, Dense, Dropout, Input, LSTM
from tensorflow.keras.models import Model
from tensorflow.keras.optimizers import Adam
from tensorflow.keras.utils import to_categorical

SCRIPT_DIR = Path(__file__).resolve().parent
MODULE_ROOT = SCRIPT_DIR.parent
sys.path.insert(0, str(MODULE_ROOT))
sys.path.insert(0, str(MODULE_ROOT / "inference"))

from angle_features import FEATURE_COUNT  # noqa: E402

CLASSES = ["barbell_biceps_curl", "push_up", "squat"]
WINDOW_SIZE = 45


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train the multi-view 3-exercise BiLSTM model.")
    parser.add_argument("--sequence-dir", type=Path, required=True)
    parser.add_argument("--artifact-dir", type=Path, default=MODULE_ROOT / "artifacts" / "multiview_3ex_model")
    parser.add_argument("--model-path", type=Path, default=MODULE_ROOT / "models" / "multiview_3ex_classifier.keras")
    parser.add_argument("--window-stride", type=int, default=15)
    parser.add_argument("--epochs", type=int, default=35)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--max-windows-per-split", type=int, default=None, help="Optional cap for a smoke training run.")
    return parser.parse_args()


def load_split(sequence_dir: Path, split: str, stride: int) -> Tuple[np.ndarray, List[str], Counter]:
    samples: List[np.ndarray] = []
    labels: List[str] = []
    quality_counts: Counter = Counter()
    for label in CLASSES:
        for path in sorted((sequence_dir / "sequences" / split / label).glob("*.npz")):
            data = np.load(path)
            features = data["features"].astype(np.float32)
            quality = str(data["quality"].item())
            if features.ndim != 2 or features.shape[1] != FEATURE_COUNT:
                continue
            for start in range(0, len(features) - WINDOW_SIZE + 1, stride):
                samples.append(features[start : start + WINDOW_SIZE])
                labels.append(label)
                quality_counts[quality] += 1
    if not samples:
        raise ValueError(f"No valid {WINDOW_SIZE}-frame windows found for split '{split}'.")
    return np.stack(samples), labels, quality_counts


def build_model(class_count: int) -> Model:
    inputs = Input(shape=(WINDOW_SIZE, FEATURE_COUNT))
    x = Bidirectional(LSTM(64, return_sequences=True, dropout=0.2))(inputs)
    x = BatchNormalization()(x)
    x = Bidirectional(LSTM(32, dropout=0.2))(x)
    x = Dense(64, activation="relu")(x)
    x = Dropout(0.3)(x)
    outputs = Dense(class_count, activation="softmax")(x)
    model = Model(inputs, outputs, name="multiview_3ex_bilstm")
    model.compile(optimizer=Adam(learning_rate=1e-4), loss="categorical_crossentropy", metrics=["accuracy"])
    return model


def scale(scaler: StandardScaler, windows: np.ndarray) -> np.ndarray:
    values = scaler.transform(windows.reshape(-1, FEATURE_COUNT))
    return values.reshape(-1, WINDOW_SIZE, FEATURE_COUNT).astype(np.float32)


def cap_windows(
    windows: np.ndarray, labels: List[str], maximum: int | None
) -> Tuple[np.ndarray, List[str]]:
    if maximum is None or len(windows) <= maximum:
        return windows, labels
    rng = np.random.default_rng(42)
    indices = np.sort(rng.choice(len(windows), size=maximum, replace=False))
    return windows[indices], [labels[index] for index in indices]


def main() -> None:
    args = parse_args()
    X_train, labels_train, quality_train = load_split(args.sequence_dir, "train", args.window_stride)
    X_validation, labels_validation, quality_validation = load_split(args.sequence_dir, "validation", args.window_stride)
    X_test, labels_test, quality_test = load_split(args.sequence_dir, "test", args.window_stride)
    X_train, labels_train = cap_windows(X_train, labels_train, args.max_windows_per_split)
    X_validation, labels_validation = cap_windows(X_validation, labels_validation, args.max_windows_per_split)
    X_test, labels_test = cap_windows(X_test, labels_test, args.max_windows_per_split)
    encoder = LabelEncoder()
    encoder.classes_ = np.asarray(CLASSES, dtype=object)
    y_train = encoder.transform(labels_train)
    y_validation = encoder.transform(labels_validation)
    y_test = encoder.transform(labels_test)
    scaler = StandardScaler().fit(X_train.reshape(-1, FEATURE_COUNT))
    X_train = scale(scaler, X_train)
    X_validation = scale(scaler, X_validation)
    X_test = scale(scaler, X_test)
    args.artifact_dir.mkdir(parents=True, exist_ok=True)
    args.model_path.parent.mkdir(parents=True, exist_ok=True)
    checkpoint = args.model_path.with_suffix(".best.keras")
    model = build_model(len(CLASSES))
    history = model.fit(
        X_train,
        to_categorical(y_train, num_classes=len(CLASSES)),
        validation_data=(X_validation, to_categorical(y_validation, num_classes=len(CLASSES))),
        epochs=args.epochs,
        batch_size=args.batch_size,
        callbacks=[
            BackupAndRestore(backup_dir=args.artifact_dir / "training_backup"),
            EarlyStopping(monitor="val_loss", patience=6, restore_best_weights=True),
            ModelCheckpoint(checkpoint, monitor="val_loss", save_best_only=True),
        ],
        verbose=2,
    )
    test_loss, test_accuracy = model.evaluate(X_test, to_categorical(y_test, num_classes=len(CLASSES)), verbose=0)
    model.save(args.model_path)
    joblib.dump(scaler, args.artifact_dir / "feature_scaler.pkl")
    joblib.dump(encoder, args.artifact_dir / "label_encoder.pkl")
    report = {
        "classes": CLASSES,
        "window_size": WINDOW_SIZE,
        "feature_count": FEATURE_COUNT,
        "train_windows": len(X_train),
        "validation_windows": len(X_validation),
        "test_windows": len(X_test),
        "quality_windows": {
            "train": dict(quality_train),
            "validation": dict(quality_validation),
            "test": dict(quality_test),
        },
        "test_loss": float(test_loss),
        "test_accuracy": float(test_accuracy),
        "epochs_completed": len(history.history["loss"]),
        "model_path": str(args.model_path),
        "scaler_path": str(args.artifact_dir / "feature_scaler.pkl"),
        "label_encoder_path": str(args.artifact_dir / "label_encoder.pkl"),
    }
    (args.artifact_dir / "training_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
