"""Train a Penn Action pose specialist for bench press and pull-up.

Penn Action provides official 2-D joint annotations and train/test flags.  The
specialist deliberately learns only BENCH_PRESS, PULL_UP and OTHER; it will be
used as a second-stage verifier, never as a replacement for the Core model.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import tensorflow as tf
from scipy.io import loadmat
from sklearn.metrics import classification_report
from sklearn.preprocessing import LabelEncoder, StandardScaler
from tensorflow.keras.callbacks import EarlyStopping, ModelCheckpoint
from tensorflow.keras.layers import Bidirectional, Dense, Dropout, Input, LSTM
from tensorflow.keras.models import Model

CLASSES = ("bench_press", "pull_up", "other")
ACTION_MAP = {"bench_press": "bench_press", "pull_ups": "pull_up", "pullup": "pull_up", "push_ups": "other", "pushup": "other", "squats": "other", "squat": "other", "sit_ups": "other", "situp": "other"}
WINDOW = 45


def args() -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, default=Path(r"C:\Users\admin\Desktop\Penn_Action"))
    p.add_argument("--artifact-dir", type=Path, default=Path("artifacts/penn_bench_pull_specialist"))
    p.add_argument("--model-path", type=Path, default=Path("models/penn_bench_pull_specialist.keras"))
    p.add_argument("--epochs", type=int, default=35)
    p.add_argument("--dry-run", action="store_true")
    return p.parse_args()


def normalize(x: np.ndarray, y: np.ndarray, visible: np.ndarray) -> np.ndarray:
    # Penn's 13 joints: head, shoulders, elbows, wrists, hips, knees, ankles.
    points = np.stack((x, y), axis=-1).astype(np.float32)
    center = (points[:, 7] + points[:, 8]) / 2
    scale = np.linalg.norm(points[:, 1] - points[:, 2], axis=1)
    scale = np.where(scale > 5, scale, np.maximum(np.linalg.norm(points[:, 7] - points[:, 8], axis=1), 1.0))
    points = (points - center[:, None, :]) / scale[:, None, None]
    return np.concatenate((points.reshape(len(points), -1), visible.astype(np.float32)), axis=1)


def resample(sequence: np.ndarray) -> np.ndarray:
    positions = np.linspace(0, len(sequence) - 1, WINDOW)
    low, high = np.floor(positions).astype(int), np.ceil(positions).astype(int)
    weight = (positions - low)[:, None]
    return ((1 - weight) * sequence[low] + weight * sequence[high]).astype(np.float32)


def load(root: Path):
    grouped = {"train": [], "test": []}
    for path in sorted((root / "labels").glob("*.mat")):
        item = loadmat(path, squeeze_me=True)
        action = ACTION_MAP.get(str(item["action"]))
        if action is None:
            continue
        seq = normalize(np.asarray(item["x"]), np.asarray(item["y"]), np.asarray(item["visibility"]))
        if len(seq) < 2:
            continue
        split = "train" if int(item["train"]) == 1 else "test"
        grouped[split].append((resample(seq), action, path.stem))
    return grouped


def main() -> None:
    a = args(); grouped = load(a.root)
    report = {split: {label: sum(1 for _, y, _ in rows if y == label) for label in CLASSES} for split, rows in grouped.items()}
    if a.dry_run:
        print(json.dumps(report, indent=2)); return
    Xtr = np.stack([x for x, _, _ in grouped["train"]]); Xte = np.stack([x for x, _, _ in grouped["test"]])
    enc = LabelEncoder(); enc.classes_ = np.asarray(CLASSES, dtype=object)
    ytr = enc.transform([y for _, y, _ in grouped["train"]]); yte = enc.transform([y for _, y, _ in grouped["test"]])
    scaler = StandardScaler().fit(Xtr.reshape(-1, Xtr.shape[-1]))
    def scale(x): return scaler.transform(x.reshape(-1, x.shape[-1])).reshape(x.shape).astype(np.float32)
    Xtr, Xte = scale(Xtr), scale(Xte)
    inp=Input(shape=Xtr.shape[1:]); x=Bidirectional(LSTM(48))(inp); x=Dropout(.3)(x); out=Dense(len(CLASSES),activation="softmax")(x)
    model=Model(inp,out); model.compile("adam","sparse_categorical_crossentropy",metrics=["accuracy"])
    a.artifact_dir.mkdir(parents=True,exist_ok=True); a.model_path.parent.mkdir(parents=True,exist_ok=True)
    history=model.fit(Xtr,ytr,validation_split=.15,epochs=a.epochs,batch_size=32,verbose=2,callbacks=[EarlyStopping(monitor="val_loss",patience=6,restore_best_weights=True),ModelCheckpoint(a.model_path.with_suffix('.best.keras'),monitor="val_loss",save_best_only=True)])
    pred=np.argmax(model.predict(Xte,verbose=0),axis=1); loss,acc=model.evaluate(Xte,yte,verbose=0)
    model.save(a.model_path); joblib.dump(scaler,a.artifact_dir/'scaler.pkl'); joblib.dump(enc,a.artifact_dir/'label_encoder.pkl')
    result={"splits":report,"test_accuracy":float(acc),"test_loss":float(loss),"epochs":len(history.history['loss']),"report":classification_report(yte,pred,target_names=CLASSES,output_dict=True,zero_division=0)}
    (a.artifact_dir/'report.json').write_text(json.dumps(result,indent=2),encoding='utf-8'); print(json.dumps(result,indent=2))

if __name__ == '__main__': main()
