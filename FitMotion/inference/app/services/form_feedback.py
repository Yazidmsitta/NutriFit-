"""Rule-based posture feedback for the virtual coach.

The exercise classifier decides *what* the user is doing and ``RepCounter``
decides when a rep is complete.  This module has the separate responsibility
of translating 2D MediaPipe landmarks into short, actionable form cues.

Rules are intentionally conservative: an absent rule never means that a
movement is medically safe.  They are coaching cues, not a diagnosis.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

Point = Tuple[float, float]


def _normalize_exercise_label(label: Optional[str]) -> Optional[str]:
    """Normalize the API exercise id without importing the ML runtime."""
    if not label:
        return None
    normalized = " ".join(label.strip().lower().replace("_", " ").replace("-", " ").split())
    aliases = {
        "bicep curl": "barbell_biceps_curl",
        "biceps curl": "barbell_biceps_curl",
        "barbell biceps curl": "barbell_biceps_curl",
        "overhead press": "shoulder_press",
    }
    if normalized in {"auto", "auto detect", "auto detect workout"}:
        return None
    return aliases.get(normalized, normalized.replace(" ", "_"))


@dataclass(frozen=True)
class FormFeedbackResult:
    exercise: Optional[str]
    supported: bool
    posture_valid: bool
    errors: List[str] = field(default_factory=list)
    feedback: List[str] = field(default_factory=list)
    angles: Dict[str, float] = field(default_factory=dict)


def _point(landmarks: Sequence[Sequence[int]], index: int) -> Point:
    """Read a MediaPipe pixel landmark stored as ``[id, x, y]``."""
    return float(landmarks[index][1]), float(landmarks[index][2])


def _angle(landmarks: Sequence[Sequence[int]], first: int, vertex: int, third: int) -> float:
    """Return the smaller 2D joint angle in degrees, in the range [0, 180]."""
    ax, ay = _point(landmarks, first)
    bx, by = _point(landmarks, vertex)
    cx, cy = _point(landmarks, third)
    first_vector = (ax - bx, ay - by)
    second_vector = (cx - bx, cy - by)
    denominator = math.hypot(*first_vector) * math.hypot(*second_vector)
    if denominator <= 1e-6:
        return 0.0
    cosine = (first_vector[0] * second_vector[0] + first_vector[1] * second_vector[1]) / denominator
    return math.degrees(math.acos(max(-1.0, min(1.0, cosine))))


class FormFeedbackService:
    """Evaluate all catalogued exercises for conservative posture cues."""

    supported_exercises = {
        "bench_press",
        "chest_fly_machine",
        "decline_bench_press",
        "hammer_curl",
        "hip_thrust",
        "incline_bench_press",
        "lat_pulldown",
        "lateral_raise",
        "leg_extension",
        "leg_raises",
        "plank",
        "pull_up",
        "squat",
        "push_up",
        "barbell_biceps_curl",
        "romanian_deadlift",
        "russian_twist",
        "shoulder_press",
        "deadlift",
        "t_bar_row",
        "tricep_dips",
        "tricep_pushdown",
    }

    def evaluate(
        self,
        exercise: Optional[str],
        landmarks: Sequence[Sequence[int]],
        stage: Optional[str] = None,
    ) -> FormFeedbackResult:
        canonical = _normalize_exercise_label(exercise)
        if not canonical or canonical not in self.supported_exercises:
            return FormFeedbackResult(
                exercise=canonical,
                supported=False,
                posture_valid=True,
            )
        if len(landmarks) < 29:
            return FormFeedbackResult(
                exercise=canonical,
                supported=True,
                posture_valid=False,
                errors=["incomplete_pose"],
                feedback=["Place your full body inside the camera frame."],
            )

        evaluator = getattr(self, f"_evaluate_{canonical}", None)
        if evaluator is not None:
            return evaluator(landmarks, stage)
        return self._evaluate_generic(canonical, landmarks, stage)

    @staticmethod
    def _result(
        exercise: str,
        errors: List[str],
        feedback: List[str],
        angles: Dict[str, float],
    ) -> FormFeedbackResult:
        return FormFeedbackResult(
            exercise=exercise,
            supported=True,
            posture_valid=not errors,
            errors=errors,
            feedback=feedback,
            angles={name: round(value, 1) for name, value in angles.items()},
        )

    def _evaluate_squat(
        self, landmarks: Sequence[Sequence[int]], stage: Optional[str]
    ) -> FormFeedbackResult:
        left_knee = _angle(landmarks, 23, 25, 27)
        right_knee = _angle(landmarks, 24, 26, 28)
        left_hip = _angle(landmarks, 11, 23, 25)
        right_hip = _angle(landmarks, 12, 24, 26)
        knee = (left_knee + right_knee) / 2
        hip = (left_hip + right_hip) / 2
        errors: List[str] = []
        feedback: List[str] = []
        if stage == "down" and knee > 125:
            errors.append("insufficient_squat_depth")
            feedback.append("Descend davantage pour obtenir une amplitude contrôlée.")
        if stage == "down" and hip < 55:
            errors.append("excessive_torso_lean")
            feedback.append("Garde le buste plus stable pendant la descente.")
        return self._result("squat", errors, feedback, {"knee": knee, "hip": hip})

    def _evaluate_push_up(
        self, landmarks: Sequence[Sequence[int]], stage: Optional[str]
    ) -> FormFeedbackResult:
        left_elbow = _angle(landmarks, 11, 13, 15)
        right_elbow = _angle(landmarks, 12, 14, 16)
        left_body = _angle(landmarks, 11, 23, 27)
        right_body = _angle(landmarks, 12, 24, 28)
        elbow = (left_elbow + right_elbow) / 2
        body = (left_body + right_body) / 2
        errors: List[str] = []
        feedback: List[str] = []
        if stage == "down" and elbow > 125:
            errors.append("insufficient_push_up_depth")
            feedback.append("Plie davantage les coudes avant de remonter.")
        if body < 155:
            errors.append("body_not_aligned")
            feedback.append("Aligne les épaules, les hanches et les chevilles.")
        return self._result("push_up", errors, feedback, {"elbow": elbow, "body": body})

    def _evaluate_barbell_biceps_curl(
        self, landmarks: Sequence[Sequence[int]], stage: Optional[str]
    ) -> FormFeedbackResult:
        left_elbow = _angle(landmarks, 11, 13, 15)
        right_elbow = _angle(landmarks, 12, 14, 16)
        elbow = (left_elbow + right_elbow) / 2
        errors: List[str] = []
        feedback: List[str] = []
        if stage == "up" and elbow > 95:
            errors.append("incomplete_biceps_contraction")
            feedback.append("Contracte davantage les biceps en haut du mouvement.")
        return self._result("barbell_biceps_curl", errors, feedback, {"elbow": elbow})

    def _evaluate_shoulder_press(
        self, landmarks: Sequence[Sequence[int]], stage: Optional[str]
    ) -> FormFeedbackResult:
        left_elbow = _angle(landmarks, 11, 13, 15)
        right_elbow = _angle(landmarks, 12, 14, 16)
        left_shoulder_y = _point(landmarks, 11)[1]
        right_shoulder_y = _point(landmarks, 12)[1]
        left_wrist_y = _point(landmarks, 15)[1]
        right_wrist_y = _point(landmarks, 16)[1]
        elbow = (left_elbow + right_elbow) / 2
        wrists_above_shoulders = left_wrist_y < left_shoulder_y and right_wrist_y < right_shoulder_y
        errors: List[str] = []
        feedback: List[str] = []
        if stage == "up" and not wrists_above_shoulders:
            errors.append("incomplete_press_lockout")
            feedback.append("Pousse les mains au-dessus des épaules sans cambrer le dos.")
        if stage == "up" and elbow < 145:
            errors.append("incomplete_elbow_extension")
            feedback.append("Tends davantage les bras en haut du développé.")
        return self._result("shoulder_press", errors, feedback, {"elbow": elbow})

    def _evaluate_deadlift(
        self, landmarks: Sequence[Sequence[int]], stage: Optional[str]
    ) -> FormFeedbackResult:
        left_hip = _angle(landmarks, 11, 23, 25)
        right_hip = _angle(landmarks, 12, 24, 26)
        hip = (left_hip + right_hip) / 2
        errors: List[str] = []
        feedback: List[str] = []
        if stage == "down" and hip < 55:
            errors.append("excessive_deadlift_torso_lean")
            feedback.append("Garde le dos gainé et réalise le mouvement avec les hanches.")
        return self._result("deadlift", errors, feedback, {"hip": hip})

    def _evaluate_generic(
        self,
        exercise: str,
        landmarks: Sequence[Sequence[int]],
        stage: Optional[str],
    ) -> FormFeedbackResult:
        """Apply shared rules when an exercise has the same movement pattern."""
        if exercise in {"hammer_curl"}:
            return self._evaluate_curl(exercise, landmarks, stage)
        if exercise in {"bench_press", "incline_bench_press", "decline_bench_press"}:
            return self._evaluate_press(exercise, landmarks, stage)
        if exercise in {"tricep_dips", "tricep_pushdown"}:
            return self._evaluate_triceps(exercise, landmarks, stage)
        if exercise in {"lat_pulldown", "pull_up", "t_bar_row"}:
            return self._evaluate_pull(exercise, landmarks, stage)
        if exercise in {"chest_fly_machine", "lateral_raise"}:
            return self._evaluate_shoulder_raise(exercise, landmarks, stage)
        if exercise in {"romanian_deadlift", "hip_thrust", "leg_raises"}:
            return self._evaluate_hip_movement(exercise, landmarks, stage)
        if exercise == "leg_extension":
            return self._evaluate_leg_extension(landmarks, stage)
        if exercise == "plank":
            return self._evaluate_plank(landmarks, stage)
        if exercise == "russian_twist":
            return self._evaluate_russian_twist(landmarks, stage)
        # Defensive fallback: every catalog label is deliberately handled above.
        return self._result(exercise, [], [], {})

    def _evaluate_curl(
        self, exercise: str, landmarks: Sequence[Sequence[int]], stage: Optional[str]
    ) -> FormFeedbackResult:
        elbow = (_angle(landmarks, 11, 13, 15) + _angle(landmarks, 12, 14, 16)) / 2
        errors: List[str] = []
        feedback: List[str] = []
        if stage == "up" and elbow > 95:
            errors.append("incomplete_biceps_contraction")
            feedback.append("Contracte davantage les biceps en haut du mouvement.")
        return self._result(exercise, errors, feedback, {"elbow": elbow})

    def _evaluate_press(
        self, exercise: str, landmarks: Sequence[Sequence[int]], stage: Optional[str]
    ) -> FormFeedbackResult:
        elbow = (_angle(landmarks, 11, 13, 15) + _angle(landmarks, 12, 14, 16)) / 2
        errors: List[str] = []
        feedback: List[str] = []
        if stage == "up" and elbow < 150:
            errors.append("incomplete_press_extension")
            feedback.append("Tends davantage les bras avant de commencer la répétition suivante.")
        return self._result(exercise, errors, feedback, {"elbow": elbow})

    def _evaluate_triceps(
        self, exercise: str, landmarks: Sequence[Sequence[int]], stage: Optional[str]
    ) -> FormFeedbackResult:
        elbow = (_angle(landmarks, 11, 13, 15) + _angle(landmarks, 12, 14, 16)) / 2
        errors: List[str] = []
        feedback: List[str] = []
        if stage == "up" and elbow < 150:
            errors.append("incomplete_triceps_extension")
            feedback.append("Termine l'extension des coudes de manière contrôlée.")
        return self._result(exercise, errors, feedback, {"elbow": elbow})

    def _evaluate_pull(
        self, exercise: str, landmarks: Sequence[Sequence[int]], stage: Optional[str]
    ) -> FormFeedbackResult:
        elbow = (_angle(landmarks, 11, 13, 15) + _angle(landmarks, 12, 14, 16)) / 2
        errors: List[str] = []
        feedback: List[str] = []
        if stage == "down" and elbow > 145:
            errors.append("insufficient_pull_range")
            feedback.append("Ramène davantage les coudes pour compléter le tirage.")
        return self._result(exercise, errors, feedback, {"elbow": elbow})

    def _evaluate_shoulder_raise(
        self, exercise: str, landmarks: Sequence[Sequence[int]], stage: Optional[str]
    ) -> FormFeedbackResult:
        shoulder = (_angle(landmarks, 13, 11, 23) + _angle(landmarks, 14, 12, 24)) / 2
        errors: List[str] = []
        feedback: List[str] = []
        if stage == "up" and shoulder < 70:
            errors.append("insufficient_arm_elevation")
            feedback.append("Lève les bras de façon contrôlée jusqu'à une hauteur confortable.")
        return self._result(exercise, errors, feedback, {"shoulder": shoulder})

    def _evaluate_hip_movement(
        self, exercise: str, landmarks: Sequence[Sequence[int]], stage: Optional[str]
    ) -> FormFeedbackResult:
        hip = (_angle(landmarks, 11, 23, 25) + _angle(landmarks, 12, 24, 26)) / 2
        errors: List[str] = []
        feedback: List[str] = []
        if exercise == "hip_thrust" and stage == "up" and hip < 150:
            errors.append("incomplete_hip_extension")
            feedback.append("Pousse les hanches jusqu'à l'extension, sans hypercambrer le dos.")
        elif exercise == "romanian_deadlift" and stage == "down" and hip < 55:
            errors.append("excessive_torso_lean")
            feedback.append("Garde le dos gainé et fais pivoter le mouvement autour des hanches.")
        elif exercise == "leg_raises" and stage == "up" and hip < 135:
            errors.append("insufficient_leg_raise")
            feedback.append("Monte les jambes davantage tout en gardant le tronc stable.")
        return self._result(exercise, errors, feedback, {"hip": hip})

    def _evaluate_leg_extension(
        self, landmarks: Sequence[Sequence[int]], stage: Optional[str]
    ) -> FormFeedbackResult:
        knee = (_angle(landmarks, 23, 25, 27) + _angle(landmarks, 24, 26, 28)) / 2
        errors: List[str] = []
        feedback: List[str] = []
        if stage == "up" and knee < 150:
            errors.append("incomplete_knee_extension")
            feedback.append("Tends davantage les genoux, sans verrouiller brutalement l'articulation.")
        return self._result("leg_extension", errors, feedback, {"knee": knee})

    def _evaluate_plank(
        self, landmarks: Sequence[Sequence[int]], stage: Optional[str]
    ) -> FormFeedbackResult:
        body = (_angle(landmarks, 11, 23, 27) + _angle(landmarks, 12, 24, 28)) / 2
        errors: List[str] = []
        feedback: List[str] = []
        if body < 155:
            errors.append("plank_body_not_aligned")
            feedback.append("Aligne les épaules, les hanches et les chevilles pendant le gainage.")
        return self._result("plank", errors, feedback, {"body": body})

    def _evaluate_russian_twist(
        self, landmarks: Sequence[Sequence[int]], stage: Optional[str]
    ) -> FormFeedbackResult:
        wrist_x = _point(landmarks, 16)[0]
        hip_midline_x = (_point(landmarks, 23)[0] + _point(landmarks, 24)[0]) / 2
        distance = abs(wrist_x - hip_midline_x)
        errors: List[str] = []
        feedback: List[str] = []
        if distance < 25:
            errors.append("insufficient_twist_range")
            feedback.append("Tourne davantage le buste de chaque côté, avec contrôle.")
        return self._result("russian_twist", errors, feedback, {"wrist_offset": distance})
