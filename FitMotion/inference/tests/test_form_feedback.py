"""Unit tests for the first exercise-specific posture feedback rules."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.services.form_feedback import FormFeedbackService  # noqa: E402


def _pose() -> list[list[int]]:
    """Create a complete, neutral landmark list and override joints per test."""
    return [[index, 100 + index * 5, 200] for index in range(33)]


def test_push_up_reports_body_alignment_error() -> None:
    landmarks = _pose()
    # Shoulders and ankles lie above the hips, creating a clear body bend.
    landmarks[11][1:], landmarks[23][1:], landmarks[27][1:] = [100, 100], [150, 220], [200, 100]
    landmarks[12][1:], landmarks[24][1:], landmarks[28][1:] = [100, 100], [150, 220], [200, 100]
    result = FormFeedbackService().evaluate("push_up", landmarks)
    assert result.supported
    assert not result.posture_valid
    assert "body_not_aligned" in result.errors


def test_shoulder_press_reports_incomplete_lockout() -> None:
    landmarks = _pose()
    # At the top, wrists remain below shoulders in image coordinates.
    landmarks[11][1:], landmarks[15][1:] = [100, 100], [100, 160]
    landmarks[12][1:], landmarks[16][1:] = [200, 100], [200, 160]
    result = FormFeedbackService().evaluate("shoulder_press", landmarks, stage="up")
    assert "incomplete_press_lockout" in result.errors


def test_unimplemented_exercise_is_neutral() -> None:
    result = FormFeedbackService().evaluate("lat_pulldown", _pose())
    assert result.supported
    assert result.posture_valid


def test_all_catalog_exercises_have_form_feedback_support() -> None:
    exercises = {
        "barbell_biceps_curl", "bench_press", "chest_fly_machine", "deadlift",
        "decline_bench_press", "hammer_curl", "hip_thrust", "incline_bench_press",
        "lat_pulldown", "lateral_raise", "leg_extension", "leg_raises", "plank",
        "pull_up", "push_up", "romanian_deadlift", "russian_twist", "shoulder_press",
        "squat", "t_bar_row", "tricep_dips", "tricep_pushdown",
    }
    service = FormFeedbackService()
    for exercise in exercises:
        assert service.evaluate(exercise, _pose()).supported, exercise
