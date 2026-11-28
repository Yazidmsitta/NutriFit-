"""Train bench/pull specialist from Penn Action clips processed by MediaPipe."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import tensorflow as tf
from sklearn.metrics import classification_report
from sklearn.preprocessing import LabelEncoder, StandardScaler
from tensorflow.keras.callbacks import EarlyStopping, ModelCheckpoint
from tensorflow.keras.layers import Bidirectional, Dense, Dropout, Input, LSTM
from tensorflow.keras.models import Model

CLASSES = ("bench_press", "pull_up", "other")
WINDOW = 45


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sequence-dir", type=Path, default=Path("artifacts/penn_mediapipe_bench_pull/sequences"))
    parser.add_argument("--artifact-dir", type=Path, default=Path("artifacts/penn_mediapipe_bench_pull_model"))
    parser.add_argument("--model-path", type=Path, default=Path("models/penn_mediapipe_bench_pull_specialist.keras"))
    parser.add_argument("--extra-train-dir", type=Path, default=None)
    parser.add_argument("--extra-test-dir", type=Path, default=None)
    parser.add_argument("--epochs", type=int, default=35)
    return parser.parse_args()


def resample(sequence: np.ndarray) -> np.ndarray:
    positions = np.linspace(0, len(sequence) - 1, WINDOW)
    low, high = np.floor(positions).astype(int), np.ceil(positions).astype(int)
    weight = (positions - low)[:, None]
    return ((1 - weight) * sequence[low] + weight * sequence[high]).astype(np.float32)


def load_split(root: Path, split: str) -> tuple[np.ndarray, list[str], list[str]]:
    rows, labels, clip_ids = [], [], []
    skipped_corrupt = 0
    for path in sorted((root / split).glob("*/*.npz")):
        try:
            with np.load(path) as item:
                sequence = np.asarray(item["features"], dtype=np.float32)
                label = str(item["label"])
                clip_id = str(item["clip_id"])
        except (OSError, ValueError, KeyError):
            skipped_corrupt += 1
            print(f"Skipping unreadable generated sequence: {path}")
            continue
        if sequence.ndim != 2 or sequence.shape[1] != 39 or label not in CLASSES:
            continue
        rows.append(resample(sequence)); labels.append(label); clip_ids.append(clip_id)
    if not rows:
        raise RuntimeError(f"No usable {split} sequences under {root}")
    if skipped_corrupt:
        print(f"{split}: skipped {skipped_corrupt} corrupt generated sequence(s).")
    return np.stack(rows), labels, clip_ids


def load_extra_train(root: Path | None) -> tuple[np.ndarray, list[str], list[str]] | None:
    if root is None or not root.is_dir():
        return None
    rows, labels, identifiers = [], [], []
    for path in sorted(root.glob("*/*.npz")):
        try:
            with np.load(path) as item:
                sequence = np.asarray(item["features"], dtype=np.float32)
                label, clip_id = str(item["label"]), str(item["clip_id"])
        except (OSError, ValueError, KeyError):
            continue
        if sequence.ndim == 2 and sequence.shape[1] == 39 and label in CLASSES:
            rows.append(resample(sequence)); labels.append(label); identifiers.append(clip_id)
    return (np.stack(rows), labels, identifiers) if rows else None


def main() -> None:
    args = parse_args()
    X_train, y_train, _ = load_split(args.sequence_dir, "train")
    X_test, y_test, test_ids = load_split(args.sequence_dir, "test")
    extra = load_extra_train(args.extra_train_dir)
    extra_count = 0
    if extra:
        X_extra, y_extra, _ = extra
        X_train, y_train = np.concatenate((X_train, X_extra)), y_train + y_extra
        extra_count = len(y_extra)
    extra_test = load_extra_train(args.extra_test_dir)
    extra_test_count = 0
    if extra_test:
        X_extra_test, y_extra_test, ids_extra_test = extra_test
        X_test, y_test, test_ids = (
            np.concatenate((X_test, X_extra_test)),
            y_test + y_extra_test,
            test_ids + ids_extra_test,
        )
        extra_test_count = len(y_extra_test)
    encoder = LabelEncoder(); encoder.classes_ = np.asarray(CLASSES, dtype=object)
    y_train_encoded, y_test_encoded = encoder.transform(y_train), encoder.transform(y_test)
    scaler = StandardScaler().fit(X_train.reshape(-1, X_train.shape[-1]))
    def scale(values: np.ndarray) -> np.ndarray:
        return scaler.transform(values.reshape(-1, values.shape[-1])).reshape(values.shape).astype(np.float32)
    X_train, X_test = scale(X_train), scale(X_test)
    inputs = Input(shape=X_train.shape[1:])
    hidden = Bidirectional(LSTM(48))(inputs)
    hidden = Dropout(0.30)(hidden)
    outputs = Dense(len(CLASSES), activation="softmax")(hidden)
    model = Model(inputs, outputs)
    model.compile("adam", "sparse_categorical_crossentropy", metrics=["accuracy"])
    args.artifact_dir.mkdir(parents=True, exist_ok=True); args.model_path.parent.mkdir(parents=True, exist_ok=True)
    history = model.fit(
        X_train, y_train_encoded, validation_split=0.15, epochs=args.epochs, batch_size=32, verbose=2,
        callbacks=[EarlyStopping(monitor="val_loss", patience=6, restore_best_weights=True), ModelCheckpoint(args.model_path.with_suffix(".best.keras"), monitor="val_loss", save_best_only=True)],
    )
    probabilities = model(X_test, training=False).numpy()
    predicted = np.argmax(probabilities, axis=1)
    loss, accuracy = model.evaluate(X_test, y_test_encoded, verbose=0)
    model.save(args.model_path)
    joblib.dump(scaler, args.artifact_dir / "scaler.pkl")
    joblib.dump(encoder, args.artifact_dir / "label_encoder.pkl")
    report = {
        "train_clips": len(y_train), "extra_train_clips": extra_count, "extra_test_clips": extra_test_count, "test_clips": len(y_test), "test_loss": float(loss), "test_accuracy": float(accuracy),
        "epochs": len(history.history["loss"]), "test_ids": test_ids,
        "classification_report": classification_report(y_test_encoded, predicted, target_names=CLASSES, output_dict=True, zero_division=0),
    }
    (args.artifact_dir / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
