"""Small biomechanical safeguards for automatic exercise labels.

These checks do not replace the temporal classifier.  They only reject a
label when it contradicts a clear movement visible in the landmark history.
"""
from __future__ import annotations

import math
from typing import Iterable

import numpy as np


def _joint_angle(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> float:
    ba, bc = a - b, c - b
    denominator = float(np.linalg.norm(ba) * np.linalg.norm(bc))
    if denominator < 1e-6:
        return 180.0
    cosine = float(np.clip(np.dot(ba, bc) / denominator, -1.0, 1.0))
    return math.degrees(math.acos(cosine))


def has_deep_knee_flexion(landmark_history: Iterable[np.ndarray]) -> bool:
    """Return true only for a sustained squat-like knee bend.

    Biceps curls may involve small posture changes, but should not repeatedly
    bring either knee below 125 degrees.  Requiring three frames avoids a
    one-frame MediaPipe jitter becoming an exercise override.
    """
    deep_frames = 0
    for landmarks in landmark_history:
        points = np.asarray(landmarks, dtype=np.float32)
        if points.shape != (33, 4):
            continue
        left = _joint_angle(points[23, :2], points[25, :2], points[27, :2])
        right = _joint_angle(points[24, :2], points[26, :2], points[28, :2])
        if min(left, right) < 125.0:
            deep_frames += 1
            if deep_frames >= 3:
                return True
    return False


def has_deadlift_hip_hinge(landmark_history: Iterable[np.ndarray]) -> bool:
    """Recognise the conservative pose signature of a conventional deadlift.

    A deadlift and a squat both move the hips vertically, so a temporal pose
    classifier can confuse a front-view barbell deadlift with a squat.  In a
    conventional deadlift, however, the knees remain comparatively extended
    while the torso hinges forward and the hands reach the knee/bar zone.

    This is deliberately an override only for a *squat* prediction: it needs
    three matching frames to avoid re-labelling ordinary squats or a transient
    tracking error as deadlifts.
    """
    hinge_frames = 0
    for landmarks in landmark_history:
        points = np.asarray(landmarks, dtype=np.float32)
        if points.shape != (33, 4):
            continue

        hip_angles = (
            _joint_angle(points[11, :2], points[23, :2], points[25, :2]),
            _joint_angle(points[12, :2], points[24, :2], points[26, :2]),
        )
        knee_angles = (
            _joint_angle(points[23, :2], points[25, :2], points[27, :2]),
            _joint_angle(points[24, :2], points[26, :2], points[28, :2]),
        )
        wrist_to_knee = (
            float(np.linalg.norm(points[15, :2] - points[25, :2])),
            float(np.linalg.norm(points[16, :2] - points[26, :2])),
        )
        torso_hinged = float(np.mean(hip_angles)) <= 165.0
        knees_nearly_extended = float(np.mean(knee_angles)) >= 155.0
        hands_at_bar_height = float(np.mean(wrist_to_knee)) <= 0.30
        if torso_hinged and knees_nearly_extended and hands_at_bar_height:
            hinge_frames += 1
            if hinge_frames >= 3:
                return True
    return False
