"""Export two local Penn Action frame sequences as OBS-ready MP4 test clips.

This does not redistribute Penn Action.  It only converts files already
present on the user's machine into small local validation videos.
"""
from __future__ import annotations

from pathlib import Path

import cv2
from scipy.io import loadmat


ROOT = Path(r"C:\Users\admin\Desktop\Penn_Action")
OUTPUT = Path("artifacts/penn_action_demo_videos")
# Long, complete clips selected from the locally installed Penn Action corpus.
SELECTIONS = {"bench_press": "0473", "pull_up": "1173"}


def export(label: str, clip_id: str) -> Path:
    frame_dir = ROOT / "frames" / clip_id
    frames = sorted(frame_dir.glob("*.jpg"))
    if not frames:
        raise FileNotFoundError(f"No JPEG frames found in {frame_dir}")
    first = cv2.imread(str(frames[0]))
    if first is None:
        raise ValueError(f"Cannot read {frames[0]}")
    height, width = first.shape[:2]
    OUTPUT.mkdir(parents=True, exist_ok=True)
    output = OUTPUT / f"penn_{label}_{clip_id}.mp4"
    writer = cv2.VideoWriter(
        str(output), cv2.VideoWriter_fourcc(*"mp4v"), 25.0, (width, height)
    )
    if not writer.isOpened():
        raise RuntimeError("OpenCV could not open the MP4 writer")
    try:
        for frame_path in frames:
            frame = cv2.imread(str(frame_path))
            if frame is None:
                continue
            if frame.shape[:2] != (height, width):
                frame = cv2.resize(frame, (width, height))
            writer.write(frame)
    finally:
        writer.release()
    print(f"{label}: {output} ({len(frames)} source frames)")
    return output


if __name__ == "__main__":
    # Assert the labels so an accidental id change cannot create a mislabeled
    # OBS test asset.
    for label, clip_id in SELECTIONS.items():
        annotation = loadmat(ROOT / "labels" / f"{clip_id}.mat", squeeze_me=True)
        expected = "pullup" if label == "pull_up" else label
        if str(annotation["action"]) != expected:
            raise ValueError(f"{clip_id} is {annotation['action']}, expected {expected}")
        export(label, clip_id)
