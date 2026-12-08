"""Live webcam client for FitMotion.

Captures frames from the local webcam, base64-encodes them, streams them to
FitMotion's `/api/frame` endpoint, and renders live exercise prediction,
confidence, and repetition metrics directly onto the video feed.
"""
from __future__ import annotations

import base64
import argparse
import json
import queue
import sys
import threading
import time
import cv2
import numpy as np
import requests

API_BASE = "http://localhost:8000/api"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run FitMotion live exercise coaching with a webcam.")
    parser.add_argument("--exercise", default="squat", help="Exercise id, for example squat or barbell_biceps_curl.")
    parser.add_argument("--camera-index", type=int, default=0, help="OpenCV camera index (default: 0).")
    parser.add_argument("--log", default=None, help="Optional JSONL file for the observed frame results.")
    parser.add_argument("--sets", type=int, default=3)
    parser.add_argument("--target-reps", type=int, default=10)
    parser.add_argument("--rest-timer", type=int, default=30)
    parser.add_argument("--max-fps", type=float, default=10.0, help="Maximum frames sent to the API (default: 10).")
    parser.add_argument("--frame-width", type=int, default=640, help="Resize frames before upload; 0 keeps camera resolution.")
    parser.add_argument("--window-width", type=int, default=1280, help="Width of the live coaching dashboard.")
    parser.add_argument("--window-height", type=int, default=760, help="Height of the live coaching dashboard.")
    parser.add_argument("--auto-detect", action="store_true", help="Allow the classifier to switch exercises. Disabled by default for reliable guided coaching.")
    parser.add_argument("--show-classifier-debug", action="store_true", help="Show the model prediction separately from the guided exercise.")
    parser.add_argument(
        "--annotated-preview",
        action="store_true",
        help="Show server-returned annotated frames. Disabled by default because live video is smoother without them.",
    )
    return parser.parse_args()


WINDOW_TITLE = "FitMotion Live Workout"


class FrameAnalysisWorker:
    """Send a latest-only stream to the API without blocking camera display.

    The camera/UI thread keeps rendering every captured image.  This worker
    intentionally drops stale frames: for coaching, the newest pose is useful;
    analysing a backlog would make feedback arrive late.
    """

    def __init__(self, session_id: str, *, annotated_preview: bool) -> None:
        self.session_id = session_id
        self.annotated_preview = annotated_preview
        self._pending: queue.Queue[str | None] = queue.Queue(maxsize=1)
        self._result_lock = threading.Lock()
        self._latest_result: dict = {}
        self._latest_error: str | None = None
        self._result_version = 0
        self._thread = threading.Thread(target=self._run, name="posefit-frame-analysis", daemon=True)
        self._thread.start()

    def submit(self, image: str) -> None:
        """Queue only the latest captured frame; never build a delayed queue."""
        try:
            self._pending.put_nowait(image)
        except queue.Full:
            try:
                self._pending.get_nowait()
            except queue.Empty:
                return
            try:
                self._pending.put_nowait(image)
            except queue.Full:
                pass

    def snapshot(self) -> tuple[dict, str | None, int]:
        with self._result_lock:
            return dict(self._latest_result), self._latest_error, self._result_version

    def close(self) -> None:
        # Do not wait forever if the local API is stopped while closing.
        try:
            self._pending.put_nowait(None)
        except queue.Full:
            try:
                self._pending.get_nowait()
            except queue.Empty:
                pass
            self._pending.put_nowait(None)
        self._thread.join(timeout=3)

    def _run(self) -> None:
        with requests.Session() as http:
            while True:
                image = self._pending.get()
                if image is None:
                    return
                try:
                    response = http.post(
                        f"{API_BASE}/frame",
                        json={
                            "session_id": self.session_id,
                            "image": image,
                            # Returning a second JPEG for every frame costs bandwidth
                            # and makes preview choppy.  It remains available on demand.
                            "return_annotated_frame": self.annotated_preview,
                        },
                        timeout=2,
                    )
                    response.raise_for_status()
                    result = response.json()
                    with self._result_lock:
                        self._latest_result = result
                        self._latest_error = None
                        self._result_version += 1
                except requests.RequestException as exc:
                    with self._result_lock:
                        self._latest_error = str(exc)


def wrap_text(text: str, max_width: int, scale: float = 0.62, thickness: int = 1) -> list[str]:
    """Wrap feedback to a pixel width so coaching tips are never clipped."""
    words = text.split()
    if not words:
        return []
    lines, current = [], ""
    for word in words:
        candidate = f"{current} {word}".strip()
        width = cv2.getTextSize(candidate, cv2.FONT_HERSHEY_SIMPLEX, scale, thickness)[0][0]
        if current and width > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def draw_dashboard(
    video: np.ndarray,
    *,
    status: str,
    exercise: str,
    confidence: float,
    reps: int,
    completed_reps: int,
    target_reps: int,
    current_set: int,
    sets: int,
    elapsed_seconds: int,
    feedback: str,
    width: int,
    height: int,
) -> np.ndarray:
    """Compose a readable dashboard instead of covering the exercise video."""
    width, height = max(900, width), max(560, height)
    canvas = np.full((height, width, 3), (18, 23, 34), dtype=np.uint8)
    header_h = 100
    panel_x = int(width * 0.68)
    canvas[:header_h] = (27, 35, 52)
    cv2.putText(canvas, "FITMOTION  |  COACH EN DIRECT", (28, 42), cv2.FONT_HERSHEY_SIMPLEX, 0.94, (100, 255, 130), 2)
    cv2.putText(canvas, "MODE AUTOMATIQUE", (30, 78), cv2.FONT_HERSHEY_SIMPLEX, 0.60, (190, 205, 225), 1)
    duration = f"{elapsed_seconds // 60:02d}:{elapsed_seconds % 60:02d}"
    cv2.putText(canvas, f"Duree : {duration}    |    Q : terminer", (width - 330, 76), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (200, 210, 225), 1)

    # Preserve aspect ratio and reserve the right panel for all coaching data.
    available_w, available_h = panel_x - 52, height - header_h - 42
    scale = min(available_w / video.shape[1], available_h / video.shape[0])
    rendered = cv2.resize(video, (max(1, int(video.shape[1] * scale)), max(1, int(video.shape[0] * scale))))
    x = 24 + (available_w - rendered.shape[1]) // 2
    y = header_h + 18 + (available_h - rendered.shape[0]) // 2
    canvas[y : y + rendered.shape[0], x : x + rendered.shape[1]] = rendered
    cv2.rectangle(canvas, (x - 2, y - 2), (x + rendered.shape[1] + 1, y + rendered.shape[0] + 1), (75, 94, 120), 2)

    cv2.rectangle(canvas, (panel_x, header_h), (width - 18, height - 20), (28, 38, 57), -1)
    cv2.putText(canvas, "EXERCICE", (panel_x + 28, header_h + 45), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (165, 185, 215), 1)
    readable_exercise = exercise.replace("_", " ").upper()
    cv2.putText(canvas, readable_exercise, (panel_x + 28, header_h + 93), cv2.FONT_HERSHEY_SIMPLEX, 0.88, (92, 255, 123), 2)
    cv2.putText(canvas, status, (panel_x + 28, header_h + 128), cv2.FONT_HERSHEY_SIMPLEX, 0.60, (255, 210, 80), 1)
    cv2.putText(canvas, f"Confiance : {confidence * 100:.1f}%", (panel_x + 28, header_h + 164), cv2.FONT_HERSHEY_SIMPLEX, 0.60, (225, 230, 240), 1)
    cv2.line(canvas, (panel_x + 26, header_h + 188), (width - 42, header_h + 188), (75, 94, 120), 1)
    cv2.putText(canvas, "REPETITIONS", (panel_x + 28, header_h + 230), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (165, 185, 215), 1)
    cv2.putText(canvas, str(reps), (panel_x + 28, header_h + 308), cv2.FONT_HERSHEY_SIMPLEX, 2.25, (255, 255, 255), 3)
    cv2.putText(canvas, f"Serie : {current_set}/{sets}", (panel_x + 150, header_h + 258), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (225, 230, 240), 1)
    cv2.putText(canvas, f"Objectif : {completed_reps}/{target_reps}", (panel_x + 150, header_h + 292), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (225, 230, 240), 1)
    cv2.line(canvas, (panel_x + 26, header_h + 334), (width - 42, header_h + 334), (75, 94, 120), 1)
    cv2.putText(canvas, "CONSEIL DU COACH", (panel_x + 28, header_h + 378), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (255, 210, 80), 1)
    feedback_y = header_h + 418
    for line in wrap_text(feedback, width - panel_x - 56, scale=0.68):
        cv2.putText(canvas, line, (panel_x + 28, feedback_y), cv2.FONT_HERSHEY_SIMPLEX, 0.68, (245, 245, 245), 1)
        feedback_y += 34
        if feedback_y > height - 45:
            break
    return canvas


def show_session_summary(metrics: dict, duration_seconds: float, width: int, height: int) -> None:
    """Keep a readable end-of-session report on screen until the user closes it."""
    width, height = max(900, width), max(560, height)
    canvas = np.full((height, width, 3), (18, 23, 34), dtype=np.uint8)
    cv2.putText(canvas, "BILAN DE SEANCE", (54, 76), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (100, 255, 130), 3)
    cv2.putText(canvas, "Resume automatique de votre entrainement", (56, 108), cv2.FONT_HERSHEY_SIMPLEX, 0.56, (190, 205, 225), 1)
    cv2.line(canvas, (54, 128), (width - 54, 128), (75, 94, 120), 2)
    exercise = str(metrics.get("exercise") or "aucun").replace("_", " ").upper()
    duration = int(duration_seconds)
    total_reps = int(metrics.get("total_reps", 0))
    target_reps = int(metrics.get("target_reps", 0))
    completed_reps = int(metrics.get("completed_reps", 0))
    sets = int(metrics.get("sets", 1))
    current_set = int(metrics.get("current_set", 1))
    pace = (total_reps / max(duration / 60, 1 / 60)) if total_reps else 0.0
    objective_reached = bool(metrics.get("session_complete"))
    rows = [
        ("Dernier exercice", exercise),
        ("Repetitions totales", str(total_reps)),
        ("Cadence moyenne", f"{pace:.1f} reps/min"),
        ("Duree", f"{duration // 60:02d}:{duration % 60:02d}"),
    ]
    y = 184
    for label, value in rows:
        cv2.putText(canvas, label.upper(), (70, y), cv2.FONT_HERSHEY_SIMPLEX, 0.57, (165, 185, 215), 1)
        cv2.putText(canvas, value, (70, y + 38), cv2.FONT_HERSHEY_SIMPLEX, 0.82, (255, 255, 255), 2)
        y += 92

    totals = metrics.get("exercise_totals") or {}
    panel_x = width // 2 + 20
    cv2.rectangle(canvas, (panel_x, 158), (width - 54, height - 100), (28, 38, 57), -1)
    cv2.putText(canvas, "OBJECTIF", (panel_x + 26, 204), cv2.FONT_HERSHEY_SIMPLEX, 0.63, (255, 210, 80), 1)
    objective_text = f"Serie {current_set}/{sets}  |  {completed_reps}/{target_reps} reps"
    objective_colour = (100, 255, 130) if objective_reached else (245, 245, 245)
    cv2.putText(canvas, objective_text, (panel_x + 26, 242), cv2.FONT_HERSHEY_SIMPLEX, 0.66, objective_colour, 1)
    status = "OBJECTIF ATTEINT" if objective_reached else "SEANCE TERMINEE"
    cv2.putText(canvas, status, (panel_x + 26, 286), cv2.FONT_HERSHEY_SIMPLEX, 0.76, objective_colour, 2)
    cv2.putText(canvas, "EXERCICES DETECTES", (panel_x + 26, 342), cv2.FONT_HERSHEY_SIMPLEX, 0.60, (165, 185, 215), 1)
    if totals:
        y = 382
        for name, count in totals.items():
            line = f"{str(name).replace('_', ' ').title()} : {count} reps"
            cv2.putText(canvas, line, (panel_x + 26, y), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (245, 245, 245), 1)
            y += 34
            if y > height - 132:
                break
    else:
        cv2.putText(canvas, "Aucune repetition validee", (panel_x + 26, 382), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (190, 205, 225), 1)
    cv2.putText(canvas, "Appuyez sur Q, Entree ou Echap pour fermer", (70, height - 42), cv2.FONT_HERSHEY_SIMPLEX, 0.58, (190, 205, 225), 1)
    cv2.imshow(WINDOW_TITLE, canvas)
    while True:
        key = cv2.waitKey(50) & 0xFF
        if key in (ord("q"), 13, 27):
            break


def main() -> None:
    args = parse_args()
    print("[1/3] Checking API server...")
    try:
        health = requests.get(f"{API_BASE}/health", timeout=5).json()
        print(f"Server is {health.get('status')}! Classifier loaded: {health.get('classifier_loaded')}")
    except Exception as exc:
        print(f"Error: Could not reach FitMotion server at {API_BASE}: {exc}")
        print("Please start the server first with a FitMotion launcher or 'python -m uvicorn inference.main:app'")
        sys.exit(1)

    mode = "automatic" if args.auto_detect else "guided"
    selected_exercise = None if args.auto_detect else args.exercise
    label = "automatic detection" if args.auto_detect else f"'{args.exercise}'"
    print(f"\n[2/3] Starting {mode} workout session for {label}...")
    session = requests.post(
        f"{API_BASE}/session/start",
        json={
            "exercise": selected_exercise,
            "auto_detect": args.auto_detect,
            "sets": args.sets,
            "target_reps": args.target_reps,
            "rest_timer": args.rest_timer,
        },
    ).json()
    sid = session["session_id"]
    print(f"Session started! ID: {sid}")

    print("\n[3/3] Opening webcam dashboard. Press 'q' on the window to quit...\n")
    cap = cv2.VideoCapture(args.camera_index, cv2.CAP_DSHOW)
    if not cap.isOpened():
        print(f"Error: Could not open webcam device {args.camera_index}.")
        requests.post(f"{API_BASE}/session/end", json={"session_id": sid})
        sys.exit(1)

    cv2.namedWindow(WINDOW_TITLE, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(WINDOW_TITLE, args.window_width, args.window_height)

    log_file = open(args.log, "a", encoding="utf-8") if args.log else None
    last_sent_at = 0.0
    session_started_at = time.monotonic()
    analysis_worker = FrameAnalysisWorker(sid, annotated_preview=args.annotated_preview)
    latest_result: dict = {}
    last_logged_version = -1
    last_annotated_version = -1
    annotated_preview: np.ndarray | None = None
    try:
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break

            now = time.monotonic()
            interval = 1.0 / max(args.max_fps, 1.0)
            if now - last_sent_at >= interval:
                # Resize only the inference copy.  The preview remains at the
                # camera's native rate and resolution.
                upload_frame = frame
                if args.frame_width and frame.shape[1] > args.frame_width:
                    ratio = args.frame_width / frame.shape[1]
                    upload_frame = cv2.resize(frame, (args.frame_width, int(frame.shape[0] * ratio)))
                ok, buf = cv2.imencode(".jpg", upload_frame, [cv2.IMWRITE_JPEG_QUALITY, 60])
                if ok:
                    b64_str = base64.b64encode(buf.tobytes()).decode("utf-8")
                    analysis_worker.submit(f"data:image/jpeg;base64,{b64_str}")
                    last_sent_at = now

            latest_result, analysis_error, result_version = analysis_worker.snapshot()
            display_frame = frame
            # The optional server annotation is deliberately opt-in.  It is
            # based on an older analysed frame, while the default view stays
            # smooth and current even during a slow inference request.
            if args.annotated_preview and result_version != last_annotated_version:
                last_annotated_version = result_version
                encoded = latest_result.get("annotated_frame")
                if encoded:
                    ann_b64 = encoded.split(",", 1)[-1]
                    ann_arr = np.frombuffer(base64.b64decode(ann_b64), dtype=np.uint8)
                    decoded = cv2.imdecode(ann_arr, cv2.IMREAD_COLOR)
                    if decoded is not None:
                        annotated_preview = decoded
            if args.annotated_preview and annotated_preview is not None:
                display_frame = annotated_preview

            cls = latest_result.get("classification", {})
            metrics = latest_result.get("metrics", {})
            feedback = latest_result.get("feedback", [])
            form_feedback = latest_result.get("form_feedback") or {}

            # Information is rendered beside the video, not over it, so both
            # movement and complete coaching guidance remain readable.
            classifier_ready = bool(cls.get("ready"))
            stable_prediction = bool(cls.get("stable_prediction"))
            detected = cls.get("exercise")
            if not classifier_ready:
                ex_name = "Analyse..."
                status_text = "Analyse du mouvement en cours"
            elif not stable_prediction:
                # A raw candidate is not a detected exercise.  Showing its
                # name prominently caused misleading states such as a squat
                # temporarily appearing as a biceps curl before the temporal
                # classifier had actually accepted that label.
                ex_name = "Analyse..."
                status_text = "Verification du mouvement — aucun comptage"
            elif detected == "unknown":
                ex_name = "Inconnu"
                status_text = "Mouvement non pris en charge"
            else:
                ex_name = metrics.get("exercise") or detected or "Analyse..."
                status_text = "Exercice confirme"
            conf = float(cls.get("confidence", 0.0))
            reps = int(metrics.get("total_reps", metrics.get("completed_reps", 0)))
            completed_reps = int(metrics.get("completed_reps", 0))
            target_reps = int(metrics.get("target_reps", args.target_reps))
            current_set = int(metrics.get("current_set", 1))
            sets = int(metrics.get("sets", args.sets))
            posture_tip = (form_feedback.get("feedback") or [None])[0]
            tip = posture_tip or (feedback[0] if feedback else "Placez-vous entierement dans le cadre.")
            if analysis_error and not latest_result:
                tip = "Connexion a l'analyse en cours..."
            dashboard = draw_dashboard(
                display_frame,
                status=status_text,
                exercise=ex_name,
                confidence=conf,
                reps=reps,
                completed_reps=completed_reps,
                target_reps=target_reps,
                current_set=current_set,
                sets=sets,
                elapsed_seconds=int(time.monotonic() - session_started_at),
                feedback=str(tip),
                width=args.window_width,
                height=args.window_height,
            )

            if log_file and result_version != last_logged_version:
                last_logged_version = result_version
                log_file.write(json.dumps({
                    "at": time.time(),
                    "exercise": cls.get("exercise"),
                    "confidence": conf,
                    "reps": reps,
                    "form_feedback": form_feedback,
                    "feedback": feedback,
                }) + "\n")
                log_file.flush()

            cv2.imshow(WINDOW_TITLE, dashboard)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
    finally:
        analysis_worker.close()
        if log_file:
            log_file.close()
        cap.release()
        summary_metrics: dict = {}
        summary_duration = time.monotonic() - session_started_at
        try:
            ended = requests.post(f"{API_BASE}/session/end", json={"session_id": sid}, timeout=5).json()
            summary_metrics = ended.get("metrics") or {}
            summary_duration = float(ended.get("duration_seconds", summary_duration))
        except Exception as exc:
            print(f"Could not retrieve session summary: {exc}")
        if summary_metrics:
            show_session_summary(summary_metrics, summary_duration, args.window_width, args.window_height)
        cv2.destroyAllWindows()
        print(f"Session {sid} ended.")


if __name__ == "__main__":
    main()

