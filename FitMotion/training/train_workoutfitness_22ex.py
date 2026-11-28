"""Train a 22-exercise classifier from the prepared Workout/Fitness Video data.

The input split is defined at video level by the preparation script.  This
trainer never re-splits windows, so frames from an evaluation video cannot leak
into training.  Since subjects are not supplied by the source dataset, this is
a video-disjoint evaluation, not a person-disjoint claim.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import joblib
import numpy as np
import tensorflow as tf
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.utils.class_weight import compute_class_weight
from tensorflow.keras.callbacks import BackupAndRestore, EarlyStopping, ModelCheckpoint, ReduceLROnPlateau
from tensorflow.keras.layers import BatchNormalization, Bidirectional, Dense, Dropout, Input, LSTM
from tensorflow.keras.models import Model
from tensorflow.keras.optimizers import Adam
from tensorflow.keras.utils import to_categorical

SCRIPT_DIR = Path(__file__).resolve().parent
MODULE_ROOT = SCRIPT_DIR.parent
sys.path.insert(0, str(MODULE_ROOT))
sys.path.insert(0, str(MODULE_ROOT / "inference"))
from angle_features import FEATURE_COUNT  # noqa: E402

CLASSES = [
    "barbell_biceps_curl", "bench_press", "chest_fly_machine", "deadlift",
    "decline_bench_press", "hammer_curl", "hip_thrust", "incline_bench_press",
    "lat_pulldown", "lateral_raise", "leg_extension", "leg_raises", "plank",
    "pull_up", "push_up", "romanian_deadlift", "russian_twist", "shoulder_press",
    "squat", "t_bar_row", "tricep_dips", "tricep_pushdown",
]
WINDOW_SIZE = 45


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train PoseFit from video-disjoint Workout/Fitness sequences.")
    parser.add_argument("--sequence-dir", type=Path, default=MODULE_ROOT / "artifacts" / "workoutfitness_22ex")
    parser.add_argument("--artifact-dir", type=Path, default=MODULE_ROOT / "artifacts" / "workoutfitness_22ex_model")
    parser.add_argument("--model-path", type=Path, default=MODULE_ROOT / "models" / "workoutfitness_22ex_classifier.keras")
    parser.add_argument("--window-stride", type=int, default=15)
    parser.add_argument("--max-windows-per-class", type=int, default=320)
    parser.add_argument("--min-pose-frames", type=int, default=10)
    parser.add_argument("--epochs", type=int, default=40)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def resample(features: np.ndarray, length: int) -> np.ndarray:
    positions = np.linspace(0, len(features) - 1, length)
    low = np.floor(positions).astype(int)
    high = np.ceil(positions).astype(int)
    weight = (positions - low).astype(np.float32)[:, None]
    return ((1.0 - weight) * features[low] + weight * features[high]).astype(np.float32)


def windows_for_video(features: np.ndarray, stride: int) -> list[np.ndarray]:
    if len(features) < WINDOW_SIZE:
        return [resample(features, WINDOW_SIZE)]
    starts = list(range(0, len(features) - WINDOW_SIZE + 1, stride))
    final_start = len(features) - WINDOW_SIZE
    if starts[-1] != final_start:
        starts.append(final_start)
    return [features[start : start + WINDOW_SIZE] for start in starts]


def load_split(sequence_dir: Path, split: str, stride: int, minimum: int, maximum: int | None):
    grouped: dict[str, list[tuple[np.ndarray, str]]] = defaultdict(list)
    rejected: list[str] = []
    for label in CLASSES:
        for path in sorted((sequence_dir / "sequences" / split / label).glob("*.npz")):
            data = np.load(path)
            features = data["features"].astype(np.float32)
            if features.ndim != 2 or features.shape[1] != FEATURE_COUNT or len(features) < minimum:
                rejected.append(str(path))
                continue
            grouped[label].extend((window, str(path)) for window in windows_for_video(features, stride))
    samples: list[np.ndarray] = []
    labels: list[str] = []
    video_ids: list[str] = []
    distribution: dict[str, int] = {}
    for label in CLASSES:
        rows = grouped[label]
        if maximum is not None and len(rows) > maximum:
            chosen = np.random.default_rng(f"posefit-cap-{split}-{label}").choice(len(rows), maximum, replace=False)
            rows = [rows[index] for index in sorted(chosen)]
        distribution[label] = len(rows)
        for window, video_id in rows:
            samples.append(window)
            labels.append(label)
            video_ids.append(video_id)
    if not samples:
        raise ValueError(f"No valid windows for {split}.")
    return np.stack(samples), labels, video_ids, distribution, rejected


def build_model(class_count: int) -> Model:
    inputs = Input(shape=(WINDOW_SIZE, FEATURE_COUNT))
    x = Bidirectional(LSTM(64, return_sequences=True, dropout=0.2))(inputs)
    x = BatchNormalization()(x)
    x = Bidirectional(LSTM(32, dropout=0.2))(x)
    x = Dense(96, activation="relu")(x)
    x = Dropout(0.35)(x)
    outputs = Dense(class_count, activation="softmax")(x)
    model = Model(inputs, outputs, name="workoutfitness_22ex_bilstm")
    model.compile(optimizer=Adam(learning_rate=1e-4), loss="categorical_crossentropy", metrics=["accuracy"])
    return model


def scale(scaler: StandardScaler, windows: np.ndarray) -> np.ndarray:
    return scaler.transform(windows.reshape(-1, FEATURE_COUNT)).reshape(-1, WINDOW_SIZE, FEATURE_COUNT).astype(np.float32)


def main() -> None:
    args = parse_args()
    loaded = {}
    for split in ("train", "validation", "test"):
        limit = args.max_windows_per_class if split == "train" else None
        loaded[split] = load_split(args.sequence_dir, split, args.window_stride, args.min_pose_frames, limit)
    X_train, labels_train, _, train_distribution, rejected_train = loaded["train"]
    X_validation, labels_validation, _, validation_distribution, rejected_validation = loaded["validation"]
    X_test, labels_test, _, test_distribution, rejected_test = loaded["test"]
    encoder = LabelEncoder()
    encoder.classes_ = np.asarray(CLASSES, dtype=object)
    y_train, y_validation, y_test = (encoder.transform(values) for values in (labels_train, labels_validation, labels_test))
    report = {
        "classes": CLASSES, "split_unit": "video", "window_size": WINDOW_SIZE,
        "feature_count": FEATURE_COUNT, "windows": {"train": len(X_train), "validation": len(X_validation), "test": len(X_test)},
        "windows_per_class": {"train": train_distribution, "validation": validation_distribution, "test": test_distribution},
        "rejected_videos": {"train": rejected_train, "validation": rejected_validation, "test": rejected_test},
        "warning": "The source dataset has no participant IDs; results are video-disjoint, not subject-disjoint.",
    }
    if args.dry_run:
        print(json.dumps(report, indent=2))
        return
    scaler = StandardScaler().fit(X_train.reshape(-1, FEATURE_COUNT))
    X_train, X_validation, X_test = (scale(scaler, values) for values in (X_train, X_validation, X_test))
    class_weights = compute_class_weight("balanced", classes=np.arange(len(CLASSES)), y=y_train)
    args.artifact_dir.mkdir(parents=True, exist_ok=True)
    args.model_path.parent.mkdir(parents=True, exist_ok=True)
    model = build_model(len(CLASSES))
    history = model.fit(X_train, to_categorical(y_train, len(CLASSES)), validation_data=(X_validation, to_categorical(y_validation, len(CLASSES))),
        epochs=args.epochs, batch_size=args.batch_size, class_weight=dict(enumerate(class_weights)), verbose=2,
        callbacks=[BackupAndRestore(backup_dir=args.artifact_dir / "training_backup"), EarlyStopping(monitor="val_loss", patience=7, restore_best_weights=True), ReduceLROnPlateau(monitor="val_loss", patience=3, factor=0.5), ModelCheckpoint(args.model_path.with_suffix(".best.keras"), monitor="val_loss", save_best_only=True)])
    loss, accuracy = model.evaluate(X_test, to_categorical(y_test, len(CLASSES)), verbose=0)
    model.save(args.model_path)
    joblib.dump(scaler, args.artifact_dir / "feature_scaler.pkl")
    joblib.dump(encoder, args.artifact_dir / "label_encoder.pkl")
    report.update({"test_loss": float(loss), "test_accuracy": float(accuracy), "epochs_completed": len(history.history["loss"]), "model_path": str(args.model_path)})
    (args.artifact_dir / "training_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
