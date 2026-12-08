"""Penn Action bench/pull specialist fed from MediaPipe landmarks."""
from collections import deque
from pathlib import Path
from threading import Lock
import numpy as np
import joblib
from tensorflow.keras.models import load_model

PENN_FROM_MEDIAPIPE = (0, 11, 12, 13, 14, 15, 16, 23, 24, 25, 26, 27, 28)


class PennBenchPullSpecialist:
    def __init__(
        self,
        model_path: Path,
        scaler_path: Path,
        encoder_path: Path,
        window: int = 45,
        prediction_interval: int = 5,
    ):
        self.window = window
        self.prediction_interval = max(1, prediction_interval)
        self.frames = deque(maxlen=window)
        self.lock = Lock()
        self.error = None
        self._frames_since_prediction = 0
        self._last_prediction = ("unknown", 0.0, False)
        self._prediction_history = deque(maxlen=3)
        try:
            self.model = load_model(model_path, compile=False)
            self.scaler = joblib.load(scaler_path)
            self.encoder = joblib.load(encoder_path)
        except Exception as exc:
            self.model = self.scaler = self.encoder = None; self.error = str(exc)

    @property
    def ready(self) -> bool: return self.model is not None

    @property
    def frames_collected(self) -> int:
        """Number of pose frames currently available for the rolling window."""
        return len(self.frames)

    @staticmethod
    def penn_features(landmarks) -> np.ndarray:
        arr = np.asarray(landmarks, dtype=np.float32)
        if arr.shape != (33, 4): raise ValueError(f"Expected MediaPipe (33,4), got {arr.shape}")
        chosen = arr[list(PENN_FROM_MEDIAPIPE)]
        points, visibility = chosen[:, :2], chosen[:, 3]
        center = (points[7] + points[8]) / 2
        scale = np.linalg.norm(points[1] - points[2])
        if scale < 1e-5: scale = max(float(np.linalg.norm(points[7] - points[8])), 1.0)
        points = (points - center) / scale
        return np.concatenate((points.reshape(-1), visibility)).astype(np.float32)

    def reset(self):
        self.frames.clear()
        self._frames_since_prediction = 0
        self._last_prediction = ("unknown", 0.0, False)
        self._prediction_history.clear()

    def pull_up_confirmed(self, min_confidence: float = 0.82) -> bool:
        """Require three independent specialist outputs before activation."""
        return (
            len(self._prediction_history) == self._prediction_history.maxlen
            and all(label == "pull_up" and confidence >= min_confidence
                    for label, confidence in self._prediction_history)
        )

    def predict(self, landmarks):
        if not self.ready: raise RuntimeError(self.error or "Penn specialist not loaded")
        self.frames.append(self.penn_features(landmarks))
        if len(self.frames) < self.window: return None, 0.0, False
        self._frames_since_prediction += 1
        if (
            self._last_prediction[2]
            and self._frames_since_prediction < self.prediction_interval
        ):
            return self._last_prediction
        window = np.asarray(self.frames, dtype=np.float32)
        scaled = self.scaler.transform(window).reshape(1, self.window, -1)
        with self.lock: probs = self.model(scaled, training=False).numpy()[0]
        idx = int(np.argmax(probs)); label = str(self.encoder.classes_[idx])
        self._frames_since_prediction = 0
        self._last_prediction = ("unknown" if label == "other" else label), float(probs[idx]), True
        self._prediction_history.append(self._last_prediction[:2])
        return self._last_prediction
