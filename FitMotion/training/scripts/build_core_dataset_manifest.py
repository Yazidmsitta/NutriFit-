"""Build a provenance-preserving manifest for the automatic Core dataset.

Only sources with an explicit compatible license are included.  The Kaggle
Workout/Fitness dataset is deliberately excluded here; it remains available for
internal experiments only until its redistribution terms are confirmed.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Create the license-aware PoseFit Core dataset manifest.")
    parser.add_argument("--multiview-root", type=Path, default=Path(r"C:\Users\admin\Desktop\A Multi-View Raw Video Dataset of Seven Fitness Ex"))
    parser.add_argument("--free-db-root", type=Path, default=ROOT / "dataset" / "external_sources" / "free_exercise_db_core")
    parser.add_argument("--genai-root", type=Path, default=ROOT / "external_sources" / "genai-mvs")
    parser.add_argument(
        "--mydeadlift-root",
        type=Path,
        default=Path(os.getenv("MYDEADLIFT_ROOT", str(ROOT / "dataset" / "external_sources" / "mydeadlift"))),
    )
    parser.add_argument("--output-dir", type=Path, default=ROOT / "artifacts" / "core_automatic_dataset")
    return parser.parse_args()


def files(root: Path):
    if root.is_dir():
        yield from sorted(path for path in root.rglob("*") if path.is_file() and path.suffix.casefold() in VIDEO_EXTENSIONS)


def add(rows: list[dict[str, str]], path: Path, label: str, source: str, license_name: str, split: str = "unassigned") -> None:
    rows.append({"path": str(path), "label": label, "source": source, "license": license_name, "source_split": split})


def main() -> None:
    args = parse_args()
    rows: list[dict[str, str]] = []
    # CC BY 4.0 multi-view videos: retain their quality/view directory metadata
    # in the raw path; split assignment happens later by subject.
    exercise_root = args.multiview_root / "Dataset Exercise-wise"
    mapping = {"squat": "squat", "push_up": "push_up", "bicep_curl": "biceps_curl", "shoulder": "shoulder_press"}
    for source_name, label in mapping.items():
        for path in files(exercise_root / source_name):
            add(rows, path, label, "multiview_7ex", "CC-BY-4.0")
    # MIT references are valuable visual/equipment examples, but their two
    # actors are tracked as a distinct source so they cannot dominate testing.
    for path in files(args.free_db_root):
        add(rows, path, path.parent.name, "free_exercise_db", "MIT")
    # GenAI-MVS is CC BY 4.0 and comes with source train/val splits.
    genai_mapping = {"bench_press": "bench_press", "deadlift": "deadlift", "pullups": "pull_up", "pushups": "push_up"}
    for source_name, label in genai_mapping.items():
        for path in files(args.genai_root / source_name):
            split = path.parent.name if path.parent.name in {"train", "val"} else "unassigned"
            add(rows, path, label, "genai_mvs", "CC-BY-4.0", split)
    # Optional CC BY 4.0 source: its filenames contain participant IDs such
    # as GB_S01_R01.mp4, preserved by the feature-preparation split logic.
    for path in files(args.mydeadlift_root):
        add(rows, path, "deadlift", "mydeadlift", "CC-BY-4.0")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    with (args.output_dir / "manifest.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=["path", "label", "source", "license", "source_split"])
        writer.writeheader()
        writer.writerows(rows)
    counts = Counter((row["label"], row["source"]) for row in rows)
    report = {
        "video_count": len(rows),
        "by_label_and_source": {f"{label}:{source}": count for (label, source), count in sorted(counts.items())},
        "allowed_licenses": ["CC-BY-4.0", "MIT"],
        "optional_sources": {
            "mydeadlift": "Place the official archive under dataset/external_sources/mydeadlift to include its subject-labelled clips."
        },
        "excluded_sources": {"workoutfitness": "License not confirmed; experimental only."},
    }
    (args.output_dir / "source_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
