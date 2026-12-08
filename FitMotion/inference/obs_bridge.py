import argparse
import base64
import time

import cv2
import numpy as np
import requests


parser = argparse.ArgumentParser()
parser.add_argument("--camera-index", type=int, default=0)
parser.add_argument("--exercise", default="squat")
parser.add_argument("--fps", type=float, default=10)
args = parser.parse_args()

api_url = "http://127.0.0.1:8000"

camera = cv2.VideoCapture(args.camera_index, cv2.CAP_DSHOW)

if not camera.isOpened():
    raise RuntimeError(
        f"Impossible d'ouvrir la caméra index {args.camera_index}. "
        "Essaie --camera-index 1 ou 2."
    )

session_response = requests.post(
    f"{api_url}/api/session/start",
    json={
        "exercise": args.exercise,
        "sets": 1,
        "target_reps": 10,
        "rest_timer": 30,
    },
    timeout=15,
)

session_response.raise_for_status()
session_id = session_response.json()["session_id"]

print(f"Session démarrée : {session_id}")
print("Appuie sur Q ou Échap pour arrêter.")

try:
    while True:
        ok, frame = camera.read()

        if not ok:
            print("Impossible de lire une image depuis OBS.")
            break

        encoded_ok, buffer = cv2.imencode(
            ".jpg",
            frame,
            [cv2.IMWRITE_JPEG_QUALITY, 80],
        )

        if not encoded_ok:
            continue

        image_base64 = base64.b64encode(buffer).decode("ascii")

        response = requests.post(
            f"{api_url}/api/frame",
            json={
                "session_id": session_id,
                "image": f"data:image/jpeg;base64,{image_base64}",
                "return_annotated_frame": True,
            },
            timeout=20,
        )

        if response.status_code != 200:
            print("Erreur API :", response.status_code, response.text[:300])
            continue

        result = response.json()
        display_frame = frame

        annotated = result.get("annotated_frame")
        if annotated and "," in annotated:
            annotated_data = base64.b64decode(annotated.split(",", 1)[1])
            display_frame = cv2.imdecode(
                np.frombuffer(annotated_data, dtype=np.uint8),
                cv2.IMREAD_COLOR,
            )

        cv2.imshow("FitMotion - OBS Virtual Camera", display_frame)

        key = cv2.waitKey(1) & 0xFF
        if key in (ord("q"), 27):
            break

        time.sleep(1 / args.fps)

finally:
    requests.post(
        f"{api_url}/api/session/end",
        json={"session_id": session_id},
        timeout=10,
    )
    camera.release()
    cv2.destroyAllWindows()
