"""Create a body-aligned copy of extracted multi-view PoseFit features."""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
MODULE_ROOT = SCRIPT_DIR.parent.parent
sys.path.insert(0, str(MODULE_ROOT / "inference"))

from angle_features import RIGHT_SHOULDER, LEFT_SHOULDER  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Align extracted pose features to the shoulder axis.")
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    return parser.parse_args()


def align_features(features: np.ndarray) -> np.ndarray:
    output = features.copy()
    landmarks = output[:, :132].reshape(-1, 33, 4)
    shoulder = landmarks[:, RIGHT_SHOULDER, :3] - landmarks[:, LEFT_SHOULDER, :3]
    yaw = np.arctan2(shoulder[:, 2], shoulder[:, 0])
    cosine, sine = np.cos(yaw), np.sin(yaw)
    x_values = landmarks[:, :, 0].copy()
    z_values = landmarks[:, :, 2].copy()
    landmarks[:, :, 0] = cosine[:, None] * x_values + sine[:, None] * z_values
    landmarks[:, :, 2] = -sine[:, None] * x_values + cosine[:, None] * z_values
    return output


def main() -> None:
    args = parse_args()
    source_sequences = args.source_dir / "sequences"
    if not source_sequences.is_dir():
        raise SystemExit(f"Missing sequences directory: {source_sequences}")
    paths = sorted(source_sequences.rglob("*.npz"))
    for index, source in enumerate(paths, start=1):
        relative = source.relative_to(args.source_dir)
        destination = args.output_dir / relative
        if destination.exists():
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        data = np.load(source)
        np.savez_compressed(
            destination,
            features=align_features(data["features"].astype(np.float32)),
            exercise=data["exercise"],
            quality=data["quality"],
            subject=data["subject"],
            view=data["view"],
            fps=data["fps"],
        )
        if index % 25 == 0 or index == len(paths):
            print(f"[{index}/{len(paths)}] {relative}", flush=True)
    for name in ("manifest.csv", "summary.json", "subject_splits.json"):
        source = args.source_dir / name
        if source.exists():
            args.output_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, args.output_dir / name)
    print(f"Aligned {len(paths)} sequences into {args.output_dir}")


if __name__ == "__main__":
    main()
