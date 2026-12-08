"""Download the explicitly approved, licensed Core reference demonstrations."""
from __future__ import annotations

import argparse
import json
import shutil
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    parser = argparse.ArgumentParser(description="Download the seven Core reference exercises (male/female).")
    parser.add_argument("--manifest", type=Path, default=ROOT / "dataset" / "external_sources" / "core_reference_manifest.json")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "dataset" / "external_sources" / "free_exercise_db_core")
    args = parser.parse_args()
    data = json.loads(args.manifest.read_text(encoding="utf-8"))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for record in data["records"]:
        for variant, url_key in (("male", "male_url"), ("female", "female_url")):
            destination = args.output_dir / record["label"] / f"{variant}.mp4"
            if destination.exists() and destination.stat().st_size > 0:
                print(f"SKIP {destination}")
                continue
            destination.parent.mkdir(parents=True, exist_ok=True)
            print(f"GET  {record['label']}/{variant}", flush=True)
            request = urllib.request.Request(record[url_key], headers={"User-Agent": "PoseFit dataset builder/1.0"})
            with urllib.request.urlopen(request, timeout=60) as response, destination.open("wb") as stream:
                shutil.copyfileobj(response, stream)
    print(f"Saved reference videos in {args.output_dir}")


if __name__ == "__main__":
    main()
