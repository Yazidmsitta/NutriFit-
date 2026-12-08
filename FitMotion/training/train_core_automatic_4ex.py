"""Train the safe first stage of PoseFit automatic recognition.

Only exercises with enough independently recorded clips are classes of this
model: squat, push-up, biceps curl and shoulder press.  Bench press, deadlift
and pull-up are intentionally folded into ``unknown`` for this first stage;
their current data volume is too small for an honest dedicated classifier.

Splits come exclusively from the preparation manifest.  In particular,
multi-view participants cannot leak between train/validation/test.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import joblib
import numpy as np
import tensorflow as tf
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.utils.class_weight import compute_class_weight
from tensorflow.keras.callbacks import BackupAndRestore, EarlyStopping, ModelCheckpoint, ReduceLROnPlateau
from tensorflow.keras.layers import BatchNormalization, Bidirectional, Dense, Dropout, Input, LSTM
from tensorflow.keras.models import Model
from tensorflow.keras.optimizers import Adam
from tensorflow.keras.utils import to_categorical

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "inference"))
from angle_features import FEATURE_COUNT  # noqa: E402

KNOWN_CLASSES = ("biceps_curl", "push_up", "shoulder_press", "squat")
CLASSES = (*KNOWN_CLASSES, "unknown")
WINDOW_SIZE = 45


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train the first safe automatic PoseFit Core model.")
    parser.add_argument("--sequence-dir", type=Path, default=ROOT / "artifacts" / "core_automatic_pose")
    parser.add_argument("--artifact-dir", type=Path, default=ROOT / "artifacts" / "core_automatic_4ex_model")
    parser.add_argument("--model-path", type=Path, default=ROOT / "models" / "core_automatic_4ex_unknown.keras")
    parser.add_argument("--window-stride", type=int, default=15)
    parser.add_argument("--max-windows-per-class", type=int, default=360)
    parser.add_argument("--min-pose-frames", type=int, default=12)
    parser.add_argument("--epochs", type=int, default=35)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--include-deadlift", action="store_true", help="Promote deadlift from unknown to a dedicated class.")
    parser.add_argument("--include-bench-pull", action="store_true", help="Promote bench press and pull-up using the local Workout/Fitness supplement.")
    parser.add_argument("--workout-sequence-dir", type=Path, default=ROOT / "artifacts" / "workoutfitness_22ex")
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def target_label(source_label: str) -> str:
    return source_label if source_label in KNOWN_CLASSES else "unknown"


def resample(features: np.ndarray, length: int) -> np.ndarray:
    positions = np.linspace(0, len(features) - 1, length)
    low = np.floor(positions).astype(int)
    high = np.ceil(positions).astype(int)
    weight = (positions - low).astype(np.float32)[:, None]
    return ((1 - weight) * features[low] + weight * features[high]).astype(np.float32)


def windows_for_video(features: np.ndarray, stride: int) -> list[np.ndarray]:
    if len(features) < WINDOW_SIZE:
        return [resample(features, WINDOW_SIZE)]
    starts = list(range(0, len(features) - WINDOW_SIZE + 1, stride))
    final = len(features) - WINDOW_SIZE
    if starts[-1] != final:
        starts.append(final)
    return [features[start : start + WINDOW_SIZE] for start in starts]


def load_split(sequence_dir: Path, split: str, stride: int, minimum: int, cap: int | None, workout_sequence_dir: Path | None = None):
    rows: list[tuple[np.ndarray, str, str]] = []
    rejected: list[str] = []
    for path in sorted((sequence_dir / "sequences" / split).glob("*/*.npz")):
        data = np.load(path)
        features = data["features"].astype(np.float32)
        if features.ndim != 2 or features.shape[1] != FEATURE_COUNT or len(features) < minimum:
            rejected.append(str(path))
            continue
        label = target_label(str(data["exercise"].item()))
        rows.extend((window, label, str(path)) for window in windows_for_video(features, stride))
    # The local Workout/Fitness archive is used only for the 7-exercise
    # candidate. It supplies bench/pull clips and many genuinely out-of-Core
    # movements for UNKNOWN. Its source has no participant IDs, so its metrics
    # remain explicitly video-disjoint.
    if workout_sequence_dir is not None:
        for path in sorted((workout_sequence_dir / "sequences" / split).glob("*/*.npz")):
            data = np.load(path)
            source_label = str(data["exercise"].item())
            if source_label in {"squat", "push_up", "barbell_biceps_curl", "shoulder_press", "deadlift"}:
                continue
            features = data["features"].astype(np.float32)
            if features.ndim != 2 or features.shape[1] != FEATURE_COUNT or len(features) < minimum:
                rejected.append(str(path))
                continue
            label = target_label(source_label)
            rows.extend((window, label, str(path)) for window in windows_for_video(features, stride))
    grouped: dict[str, list[tuple[np.ndarray, str, str]]] = defaultdict(list)
    for row in rows:
        grouped[row[1]].append(row)
    selected: list[tuple[np.ndarray, str, str]] = []
    distribution: dict[str, int] = {}
    for label in CLASSES:
        values = grouped[label]
        if cap is not None and len(values) > cap:
            seed = int(hashlib.sha256(f"core-auto-cap:{split}:{label}".encode("utf-8")).hexdigest()[:16], 16)
            rng = np.random.default_rng(seed)
            values = [values[index] for index in sorted(rng.choice(len(values), cap, replace=False))]
        selected.extend(values)
        distribution[label] = len(values)
    if not selected:
        raise ValueError(f"No usable {split} windows.")
    return np.stack([row[0] for row in selected]), [row[1] for row in selected], [row[2] for row in selected], distribution, rejected


def build_model() -> Model:
    inputs = Input(shape=(WINDOW_SIZE, FEATURE_COUNT))
    x = Bidirectional(LSTM(64, return_sequences=True, dropout=0.2))(inputs)
    x = BatchNormalization()(x)
    x = Bidirectional(LSTM(32, dropout=0.2))(x)
    x = Dense(96, activation="relu")(x)
    x = Dropout(0.35)(x)
    output = Dense(len(CLASSES), activation="softmax")(x)
    model = Model(inputs, output, name="posefit_core_automatic_4ex_unknown")
    model.compile(optimizer=Adam(learning_rate=1e-4), loss="categorical_crossentropy", metrics=["accuracy"])
    return model


def scale(scaler: StandardScaler, values: np.ndarray) -> np.ndarray:
    return scaler.transform(values.reshape(-1, FEATURE_COUNT)).reshape(-1, WINDOW_SIZE, FEATURE_COUNT).astype(np.float32)


def video_predictions(probabilities: np.ndarray, labels: np.ndarray, video_ids: list[str]) -> tuple[np.ndarray, np.ndarray]:
    grouped: dict[str, list[int]] = defaultdict(list)
    for index, video_id in enumerate(video_ids):
        grouped[video_id].append(index)
    actual, predicted = [], []
    for indexes in grouped.values():
        actual.append(int(labels[indexes[0]]))
        predicted.append(int(np.argmax(probabilities[indexes].mean(axis=0))))
    return np.asarray(actual), np.asarray(predicted)


def main() -> None:
    args = parse_args()
    global KNOWN_CLASSES, CLASSES
    if args.include_deadlift:
        KNOWN_CLASSES = (*KNOWN_CLASSES, "deadlift")
    if args.include_bench_pull:
        KNOWN_CLASSES = (*KNOWN_CLASSES, "bench_press", "pull_up")
    CLASSES = (*KNOWN_CLASSES, "unknown")
    loaded = {}
    for split in ("train", "validation", "test"):
        loaded[split] = load_split(
            args.sequence_dir, split, args.window_stride, args.min_pose_frames,
            args.max_windows_per_class if split == "train" else None,
            args.workout_sequence_dir if args.include_bench_pull else None,
        )
    X_train, y_train_text, _, train_counts, rejected_train = loaded["train"]
    X_val, y_val_text, _, val_counts, rejected_val = loaded["validation"]
    X_test, y_test_text, test_video_ids, test_counts, rejected_test = loaded["test"]
    encoder = LabelEncoder()
    encoder.classes_ = np.asarray(CLASSES, dtype=object)
    y_train, y_val, y_test = (encoder.transform(values) for values in (y_train_text, y_val_text, y_test_text))
    report: dict[str, object] = {
        "model_scope": f"{len(KNOWN_CLASSES)} automatic exercise classes plus unknown",
        "classes": list(CLASSES),
        "known_classes": list(KNOWN_CLASSES),
        "unknown_contains": [label for label in ("bench_press", "deadlift", "pull_up") if label not in KNOWN_CLASSES],
        "window_size": WINDOW_SIZE,
        "feature_count": FEATURE_COUNT,
        "split_unit": "participant for multiview; source-video otherwise",
        "windows": {"train": len(X_train), "validation": len(X_val), "test": len(X_test)},
        "windows_per_class": {"train": train_counts, "validation": val_counts, "test": test_counts},
        "rejected_sequences": {"train": rejected_train, "validation": rejected_val, "test": rejected_test},
        "production_note": "Pilot model only. Do not present classes kept in unknown as detected exercises.",
    }
    if args.dry_run:
        print(json.dumps(report, indent=2))
        return
    scaler = StandardScaler().fit(X_train.reshape(-1, FEATURE_COUNT))
    X_train, X_val, X_test = (scale(scaler, values) for values in (X_train, X_val, X_test))
    weights = compute_class_weight("balanced", classes=np.arange(len(CLASSES)), y=y_train)
    args.artifact_dir.mkdir(parents=True, exist_ok=True)
    args.model_path.parent.mkdir(parents=True, exist_ok=True)
    model = build_model()
    history = model.fit(
        X_train, to_categorical(y_train, len(CLASSES)),
        validation_data=(X_val, to_categorical(y_val, len(CLASSES))),
        epochs=args.epochs, batch_size=args.batch_size, class_weight=dict(enumerate(weights)), verbose=2,
        callbacks=[
            BackupAndRestore(backup_dir=args.artifact_dir / "training_backup"),
            EarlyStopping(monitor="val_loss", patience=7, restore_best_weights=True),
            ReduceLROnPlateau(monitor="val_loss", patience=3, factor=0.5),
            ModelCheckpoint(args.model_path.with_suffix(".best.keras"), monitor="val_loss", save_best_only=True),
        ],
    )
    test_loss, test_window_accuracy = model.evaluate(X_test, to_categorical(y_test, len(CLASSES)), verbose=0)
    probabilities = model.predict(X_test, verbose=0)
    actual_video, predicted_video = video_predictions(probabilities, y_test, test_video_ids)
    report.update({
        "test_loss": float(test_loss), "test_window_accuracy": float(test_window_accuracy),
        "test_video_accuracy": float(accuracy_score(actual_video, predicted_video)),
        "test_video_count": int(len(actual_video)), "epochs_completed": len(history.history["loss"]),
        "model_path": str(args.model_path),
    })
    (args.artifact_dir / "video_classification_report.json").write_text(
        json.dumps(classification_report(actual_video, predicted_video, labels=np.arange(len(CLASSES)), target_names=CLASSES, output_dict=True, zero_division=0), indent=2), encoding="utf-8"
    )
    np.savetxt(args.artifact_dir / "video_confusion_matrix.csv", confusion_matrix(actual_video, predicted_video, labels=np.arange(len(CLASSES))), fmt="%d", delimiter=",")
    model.save(args.model_path)
    joblib.dump(scaler, args.artifact_dir / "feature_scaler.pkl")
    joblib.dump(encoder, args.artifact_dir / "label_encoder.pkl")
    (args.artifact_dir / "training_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
