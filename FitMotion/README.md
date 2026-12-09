# FitMotion

FitMotion is the real-time exercise recognition and coaching module developed for Smart NutriFit. It reads a webcam or OBS virtual camera, estimates body landmarks with MediaPipe, recognizes supported exercises, counts repetitions, and provides movement feedback.

The project is based on the PoseFit exercise-recognition codebase. Upstream attribution and the GPL-3.0 license are retained.

## Automatic recognition

The current automatic model covers squat, push-up, barbell biceps curl, shoulder press, and deadlift, with an `unknown` class. A separate specialist can confirm pull-ups. This is a pilot set; the model should not be described as reliably recognizing every exercise in the 22-exercise catalog. Bench press is not enabled as an automatic class.

## Windows quick start

1. Create an environment and install dependencies:

   ```powershell
   py -3.11 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

2. Start the API with `start_posefit_auto_pullup_disambiguated.bat`.
3. Start the camera client with `start_webcam_auto.bat` (OBS camera index 1).

The API runs at `http://localhost:8000`. Training datasets and video files are local and are not required for inference.

## Use with the NutriFit website

The NutriFit site (`/coach` page) calls this API directly from the browser: it sends webcam frames to
`POST /api/frame` and reads the detected exercise, rep count and posture feedback. From the repository root,
`npm run dev` starts this API automatically on port 8000 with local settings (`AI_ALLOW_ANONYMOUS=1`,
`AI_CORS_ORIGINS=http://localhost:3000`). No Firebase account is needed locally.

## Main components

- `inference/`: FastAPI service, MediaPipe pose processing, classification, form feedback, and repetition counting.
- `run_webcam_test.py`: live camera client and coaching dashboard.
- `models/` and selected `artifacts/`: inference weights and their scaler/label encoder files.
- `training/`: dataset preparation, training, and evaluation scripts.

## License

GPL-3.0. See [LICENSE](LICENSE) and the attribution in the source project.
