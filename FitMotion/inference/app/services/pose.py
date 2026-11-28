import base64
from dataclasses import dataclass
from threading import Lock
from typing import Any, List, Optional

import cv2
import mediapipe as mp
import numpy as np
from angle_features import normalize_landmarks_hip_center

mp_pose = mp.solutions.pose


def crop_letterbox_borders(frame: np.ndarray) -> np.ndarray:
    """Remove substantial near-black OBS letterbox borders.

    Portrait clips played in a horizontal OBS virtual camera otherwise make
    the athlete occupy a very small part of the frame.  MediaPipe then emits
    noisier landmarks than it does on the original clip.  We only crop a
    border when it is both near-black and materially large, leaving normal
    webcam frames untouched.
    """
    if frame is None or frame.size == 0:
        return frame
    height, width = frame.shape[:2]
    if height < 32 or width < 32:
        return frame
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    columns = gray.mean(axis=0)
    rows = gray.mean(axis=1)
    darkness_limit = 8.0

    left, right = 0, width
    while left < width - 1 and columns[left] <= darkness_limit:
        left += 1
    while right > left + 1 and columns[right - 1] <= darkness_limit:
        right -= 1
    top, bottom = 0, height
    while top < height - 1 and rows[top] <= darkness_limit:
        top += 1
    while bottom > top + 1 and rows[bottom - 1] <= darkness_limit:
        bottom -= 1

    removed_x = left + (width - right)
    removed_y = top + (height - bottom)
    # Do not trim ordinary dark scenes: this rule is specifically for obvious
    # letterboxing that removes at least 10 percent of a dimension.
    if removed_x < width * 0.10 and removed_y < height * 0.10:
        return frame
    cropped = frame[top:bottom, left:right]
    if not cropped.size:
        return frame
    return cropped


@dataclass
class PoseDetection:
    pose_detected: bool
    full_body_visible: bool
    relevant_landmarks: List[List[float]]
    pixel_landmarks: List[List[int]]
    annotated_frame: np.ndarray
    raw_results: Optional[Any] = None


def decode_frame(image_payload: str) -> np.ndarray:
    """Decode a raw base64 or data-URL image payload into an OpenCV BGR frame."""
    encoded = image_payload.split(",", 1)[1] if "," in image_payload else image_payload
    encoded = "".join(encoded.split())

    try:
        image_bytes = base64.b64decode(encoded, validate=True)
    except Exception as exc:
        raise ValueError("Frame image must be valid base64.") from exc

    image_array = np.frombuffer(image_bytes, dtype=np.uint8)
    frame = cv2.imdecode(image_array, cv2.IMREAD_COLOR)
    if frame is None:
        raise ValueError("Frame image could not be decoded as JPEG/PNG/WebP.")
    return frame


def encode_frame_as_data_url(frame: np.ndarray, quality: int = 60) -> str:
    ok, buffer = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        raise ValueError("Could not encode annotated frame.")
    encoded = base64.b64encode(buffer).decode("ascii")
    return f"data:image/jpeg;base64,{encoded}"


class PoseService:
    """MediaPipe pose detector for webcam frames."""

    def __init__(
        self,
        min_detection_confidence: float = 0.5,
        min_tracking_confidence: float = 0.5,
    ):
        self._drawing_utils = mp.solutions.drawing_utils
        self._lock = Lock()
        self._pose = mp_pose.Pose(
            static_image_mode=False,
            model_complexity=0,  # Lite model: ~3x faster, sufficient for exercise detection
            enable_segmentation=False,
            min_detection_confidence=min_detection_confidence,
            min_tracking_confidence=min_tracking_confidence,
        )

    def process(self, frame: np.ndarray, draw: bool = True) -> PoseDetection:
        if frame is None or frame.size == 0:
            raise ValueError("Frame is empty.")

        frame = crop_letterbox_borders(frame)

        # Downscale large frames before pose detection for faster processing
        h, w = frame.shape[:2]
        max_dim = 480
        if max(h, w) > max_dim:
            scale = max_dim / max(h, w)
            frame = cv2.resize(frame, (int(w * scale), int(h * scale)),
                               interpolation=cv2.INTER_AREA)

        annotated_frame = frame.copy() if draw else frame
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        rgb_frame.flags.writeable = False
        with self._lock:
            results = self._pose.process(rgb_frame)
        rgb_frame.flags.writeable = True

        if not results.pose_landmarks:
            return PoseDetection(
                pose_detected=False,
                full_body_visible=False,
                relevant_landmarks=[],
                pixel_landmarks=[],
                annotated_frame=annotated_frame,
                raw_results=results,
            )

        if draw:
            self._drawing_utils.draw_landmarks(
                annotated_frame,
                results.pose_landmarks,
                mp_pose.POSE_CONNECTIONS,
            )

        raw_landmarks: List[List[float]] = []
        for landmark in results.pose_landmarks.landmark:
            raw_landmarks.append(
                [
                    float(landmark.x),
                    float(landmark.y),
                    float(landmark.z),
                    float(landmark.visibility),
                ]
            )
        # A coach should not classify or count a movement from a cropped body.
        # These joints cover upper body, hips, knees and ankles.  The modest
        # threshold permits normal side/diagonal views while rejecting a face-
        # only or upper-body-only camera framing.
        full_body_indices = (11, 12, 23, 24, 25, 26, 27, 28)
        full_body_visible = all(
            raw_landmarks[index][3] >= 0.35 for index in full_body_indices
        )
        relevant_landmarks = normalize_landmarks_hip_center(raw_landmarks).tolist()

        height, width = frame.shape[:2]
        pixel_landmarks: List[List[int]] = []
        for idx, landmark in enumerate(results.pose_landmarks.landmark):
            pixel_landmarks.append(
                [idx, int(landmark.x * width), int(landmark.y * height)]
            )

        return PoseDetection(
            pose_detected=True,
            full_body_visible=full_body_visible,
            relevant_landmarks=relevant_landmarks,
            pixel_landmarks=pixel_landmarks,
            annotated_frame=annotated_frame,
            raw_results=results,
        )

    def close(self) -> None:
        self._pose.close()
