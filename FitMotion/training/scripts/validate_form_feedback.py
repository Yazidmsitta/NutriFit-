"""Measure posture-feedback frequency on labelled landmark windows.

The source windows represent completed exercise clips.  When run against the
dataset, this script reports how often a coaching error is emitted for each
label.  A high feedback rate flags a rule that needs calibration with a human
reviewer; it is not by itself proof of bad form in the source video.
"""
from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Dict, Iterable, List

import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
MODULE_ROOT = PROJECT_ROOT.parent
sys.path.insert(0, str(MODULE_ROOT))
sys.path.insert(0, str(MODULE_ROOT / "inference"))

from app.services.form_feedback import FormFeedbackService  # noqa: E402
from app.services.rep_counter import RepCounter  # noqa: E402
from config import DATASET_WINDOWS_DIR  # noqa: E402

FRAME_WIDTH = 1280
FRAME_HEIGHT = 720
OUT_CSV = PROJECT_ROOT / "form_feedback_validation.csv"
OUT_JSON = PROJECT_ROOT / "form_feedback_validation_summary.json"


def to_pixels(frame: np.ndarray) -> List[List[int]]:
    raw = frame[:132].reshape(33, 4)
    return [
        [index, int(float(raw[index, 0]) * FRAME_WIDTH), int(float(raw[index, 1]) * FRAME_HEIGHT)]
        for index in range(33)
    ]


def windows_for(exercise: str) -> Iterable[np.ndarray]:
    directory = DATASET_WINDOWS_DIR / "win45_angles" / exercise
    for path in sorted(directory.glob("*.npy")):
        array = np.load(path)
        if array.ndim == 2 and array.shape == (45, 140):
            yield array
        elif array.ndim == 3 and array.shape[1:] == (45, 140):
            yield from array


def validate(exercise: str) -> Dict[str, object]:
    service = FormFeedbackService()
    counter = RepCounter()
    frames = 0
    error_frames = 0
    error_counts: Counter[str] = Counter()
    for window in windows_for(exercise):
        for frame in window:
            pixels = to_pixels(frame)
            rep = counter.update(exercise, pixels)
            result = service.evaluate(exercise, pixels, rep.stage)
            frames += 1
            if result.errors:
                error_frames += 1
                error_counts.update(result.errors)
    return {
        "exercise": exercise,
        "frames_seen": frames,
        "frames_with_feedback": error_frames,
        "feedback_rate": round(error_frames / frames, 4) if frames else None,
        "error_counts": dict(error_counts),
        "status": "OK" if frames else "MISSING_DATA",
    }


def main() -> None:
    service = FormFeedbackService()
    rows = [validate(exercise) for exercise in sorted(service.supported_exercises)]
    with OUT_CSV.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=["exercise", "frames_seen", "frames_with_feedback", "feedback_rate", "status", "error_counts"])
        writer.writeheader()
        for row in rows:
            writer.writerow({**row, "error_counts": json.dumps(row["error_counts"], sort_keys=True)})
    OUT_JSON.write_text(json.dumps(rows, indent=2), encoding="utf-8")
    for row in rows:
        print(f"{row['exercise']:<22} frames={row['frames_seen']:<6} feedback_rate={row['feedback_rate']} status={row['status']}")


if __name__ == "__main__":
    main()
