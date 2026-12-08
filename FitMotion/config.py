"""Single source of truth for the Exercise Recognition module.

Every path used by inference, training, or tooling must come from this file so
the module remains relocatable. Production runtime depends only on ``models/``
and ``artifacts/`` — ``dataset/`` is referenced for training only and is never
loaded at import time.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Tuple

MODULE_ROOT: Path = Path(__file__).resolve().parent
DIETIN_ROOT: Path = MODULE_ROOT
AI_ROOT: Path = MODULE_ROOT

MODELS_DIR: Path = MODULE_ROOT / "models"
ARTIFACTS_DIR: Path = MODULE_ROOT / "artifacts"
TRAINING_DIR: Path = MODULE_ROOT / "training"
INFERENCE_DIR: Path = MODULE_ROOT / "inference"
DOCS_DIR: Path = MODULE_ROOT / "docs"

DATASET_DIR: Path = MODULE_ROOT / "dataset"
DATASET_LANDMARKS_DIR: Path = DATASET_DIR / "landmarks"
DATASET_METADATA_DIR: Path = DATASET_DIR / "metadata"
DATASET_WINDOWS_DIR: Path = DATASET_DIR / "windows"
DATASET_REPORTS_DIR: Path = DATASET_DIR / "reports"

MODEL_PATH: Path = Path(
    os.getenv("AI_MODEL_PATH", str(MODELS_DIR / "core_automatic_5ex_unknown.keras"))
)
SCALER_PATH: Path = Path(
    os.getenv("AI_SCALER_PATH", str(ARTIFACTS_DIR / "core_automatic_5ex_model" / "feature_scaler.pkl"))
)
LABEL_ENCODER_PATH: Path = Path(
    os.getenv("AI_LABEL_ENCODER_PATH", str(ARTIFACTS_DIR / "core_automatic_5ex_model" / "label_encoder.pkl"))
)
TRAINING_METADATA_PATH: Path = ARTIFACTS_DIR / "training_metadata.json"
CLASS_WEIGHTS_PATH: Path = ARTIFACTS_DIR / "class_weights.json"


_DEV_ORIGINS: Tuple[str, ...] = (
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:3001",
    "http://127.0.0.1:3001",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:5174",
    "http://127.0.0.1:5174",
    "http://localhost:8080",
    "http://127.0.0.1:8080",
)


def _parse_origins(env_value: str) -> Tuple[str, ...]:
    return tuple(o.strip() for o in env_value.split(",") if o.strip())


def _resolve_cors_origins() -> Tuple[str, ...]:
    """Production origins come from AI_CORS_ORIGINS (comma separated).

    When unset we fall back to a hard-coded localhost allowlist so local
    Vite dev servers work out of the box. Wildcards are never used — they
    would defeat the same-origin protection of the Firebase ID-token cookies.
    """
    env = os.getenv("AI_CORS_ORIGINS")
    if env:
        return _parse_origins(env)
    return _DEV_ORIGINS


@dataclass(frozen=True)
class Settings:
    app_name: str = "FitMotion Exercise Recognition API"
    api_prefix: str = "/api"
    model_version: str = os.getenv("AI_MODEL_VERSION", "core_auto_5ex_pullup_disambiguated_v1")

    model_path: Path = MODEL_PATH
    scaler_path: Path = SCALER_PATH
    label_encoder_path: Path = LABEL_ENCODER_PATH

    classifier_window_size: int = 45
    classifier_feature_count: int = 140
    # Run the temporal model every N frames once the first window is complete.
    # Landmark collection still happens on every frame, while this avoids
    # executing the same TensorFlow model for nearly identical windows.
    classifier_prediction_interval: int = max(
        1, int(os.getenv("AI_CLASSIFIER_PREDICTION_INTERVAL", "3"))
    )
    classifier_body_aligned_features: bool = os.getenv(
        "AI_BODY_ALIGNED_FEATURES", "0"
    ).lower() in {"1", "true", "yes"}
    classification_confidence_threshold: float = 0.80

    default_sets: int = 1
    default_target_reps: int = 12
    default_rest_timer: int = 60

    # Session lifecycle
    session_idle_timeout_s: int = 300         # 5 min without a frame -> stale
    session_max_age_s: int = 4 * 60 * 60      # 4 h absolute lifetime
    session_cleanup_interval_s: int = 60      # background sweep cadence
    session_max_active: int = 200             # global concurrent session cap

    # CORS allowlist. Override at deploy time with the AI_CORS_ORIGINS env var.
    cors_origins: Tuple[str, ...] = field(default_factory=_resolve_cors_origins)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
