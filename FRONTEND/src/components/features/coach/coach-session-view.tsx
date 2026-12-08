"use client";

import React, { useEffect, useRef, useState, useCallback } from "react";
import { useRouter } from "next/navigation";
import {
  Volume2,
  VolumeX,
  Play,
  Pause,
  StopCircle,
  AlertTriangle,
  RotateCcw,
  Sparkles,
  CameraOff,
} from "lucide-react";
import { FilesetResolver, PoseLandmarker } from "@mediapipe/tasks-vision";
import {
  ExerciseDefinition,
  ExerciseStateMachine,
  CoachEvaluation,
  Landmark,
} from "@/lib/coach";
import { coachApiService } from "@/services/coach";
import { Button } from "@/components/ui/button";
import { useToast } from "@/components/ui/toast";
import { cn } from "@/lib/utils";

// Connexions du squelette humain (MediaPipe Pose 33 points)
const POSE_CONNECTIONS = [
  [11, 12], // épaules
  [11, 13], [13, 15], // bras gauche
  [12, 14], [14, 16], // bras droit
  [11, 23], [12, 24], // torse
  [23, 24], // hanches
  [23, 25], [25, 27], // jambe gauche
  [24, 26], [26, 28], // jambe droite
  [27, 29], [29, 31], // pied gauche
  [28, 30], [30, 32], // pied droit
];

export interface CoachSessionViewProps {
  exercise: ExerciseDefinition;
}

export function CoachSessionView({ exercise }: CoachSessionViewProps) {
  const router = useRouter();
  const { showToast } = useToast();

  const videoRef = useRef<HTMLVideoElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);

  // Instance de la machine à états de l'exercice
  const stateMachineRef = useRef<ExerciseStateMachine>(new ExerciseStateMachine(exercise));

  // Contrôles de session
  const [isPaused, setIsPaused] = useState(false);
  const [isVoiceEnabled, setIsVoiceEnabled] = useState(true);
  const [cameraError, setCameraError] = useState<string | null>(null);
  const [isModelLoading, setIsModelLoading] = useState(true);

  // Métriques HUD temps réel
  const [fps, setFps] = useState(0);
  const [secondsElapsed, setSecondsElapsed] = useState(0);
  const [evaluation, setEvaluation] = useState<CoachEvaluation>({
    currentStage: "UP",
    totalReps: 0,
    validReps: 0,
    accuracyScore: 100,
    holdSeconds: 0,
    feedbackMessage: "Initialisation de la caméra...",
    feedbackType: "info",
    keyAngles: {},
    errorsCount: {},
    isPersonVisible: true,
  });

  const lastSpokenMessageRef = useRef<string>("");
  const animationFrameIdRef = useRef<number | null>(null);
  const poseLandmarkerRef = useRef<PoseLandmarker | null>(null);
  const streamRef = useRef<MediaStream | null>(null);

  // Synthèse vocale en français
  const speakFeedback = useCallback((message: string) => {
    if (!isVoiceEnabled || typeof window === "undefined" || !window.speechSynthesis) return;
    if (message === lastSpokenMessageRef.current) return;

    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(message);
    utterance.lang = "fr-FR";
    utterance.rate = 1.05;
    window.speechSynthesis.speak(utterance);
    lastSpokenMessageRef.current = message;
  }, [isVoiceEnabled]);

  // 1. Initialisation de MediaPipe PoseLandmarker (priorité local /wasm et /models, puis CDN, GPU avec fallback CPU)
  useEffect(() => {
    let active = true;

    async function initMediaPipe() {
      try {
        // Chargement des binaires WASM (priorité locale sans dépendance réseau externe)
        let vision;
        try {
          const wasmOrigin = typeof window !== "undefined" ? window.location.origin : "";
          vision = await FilesetResolver.forVisionTasks(`${wasmOrigin}/wasm`);
        } catch (localWasmErr) {
          console.warn("WASM local indisponible, tentative via CDN:", localWasmErr);
          vision = await FilesetResolver.forVisionTasks(
            "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.35/wasm"
          );
        }

        if (!active) return;

        // Modèle Pose Landmarker (priorité au modèle local /models/pose_landmarker_lite.task, puis CDN)
        const localModelPath = "/models/pose_landmarker_lite.task";
        const cdnModelPath =
          "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task";

        let landmarker: PoseLandmarker | null = null;
        const modelPaths = [localModelPath, cdnModelPath];
        const delegates: ("GPU" | "CPU")[] = ["GPU", "CPU"];

        for (const modelPath of modelPaths) {
          for (const delegate of delegates) {
            try {
              landmarker = await PoseLandmarker.createFromOptions(vision, {
                baseOptions: {
                  modelAssetPath: modelPath,
                  delegate,
                },
                runningMode: "VIDEO",
                numPoses: 1,
                minPoseDetectionConfidence: 0.5,
                minPosePresenceConfidence: 0.5,
                minTrackingConfidence: 0.5,
              });
              if (landmarker) break;
            } catch (err) {
              // tentative suivante
            }
          }
          if (landmarker) break;
        }

        if (active) {
          if (landmarker) {
            poseLandmarkerRef.current = landmarker;
            setIsModelLoading(false);
          } else {
            throw new Error("Impossible d'initialiser PoseLandmarker (échec local et CDN)");
          }
        }
      } catch (err: any) {
        console.error("Erreur de chargement de MediaPipe PoseLandmarker:", err);
        if (active) {
          setCameraError("Impossible d'initialiser le modèle d'IA visuel.");
          setIsModelLoading(false);
        }
      }
    }

    initMediaPipe();

    return () => {
      active = false;
      if (poseLandmarkerRef.current) {
        poseLandmarkerRef.current.close();
      }
    };
  }, []);

  // 2. Initialisation de la caméra (getUserMedia, facingMode: user)
  useEffect(() => {
    async function startCamera() {
      if (cameraError) return;
      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          video: {
            facingMode: "user",
            width: { ideal: 1280 },
            height: { ideal: 720 },
            frameRate: { ideal: 30, min: 15 },
          },
          audio: false, // La vidéo n'est jamais enregistrée ni diffusée
        });

        streamRef.current = stream;
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          videoRef.current.onloadedmetadata = () => {
            videoRef.current?.play();
          };
        }
      } catch (err: any) {
        console.error("Accès à la caméra refusé:", err);
        setCameraError("Accès à la caméra refusé ou non disponible. Veuillez autoriser l'accès.");
      }
    }

    if (!isModelLoading && !cameraError) {
      startCamera();
    }

    return () => {
      // Arrêt des pistes média au démontage
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((track) => track.stop());
      }
    };
  }, [isModelLoading, cameraError]);

  // 3. Chronomètre de séance
  useEffect(() => {
    if (isPaused || isModelLoading || cameraError) return;
    const timer = setInterval(() => {
      setSecondsElapsed((prev) => prev + 1);
    }, 1000);
    return () => clearInterval(timer);
  }, [isPaused, isModelLoading, cameraError]);

  // 4. Boucle de détection requestAnimationFrame (>= 15 FPS) et rendu Canvas
  useEffect(() => {
    let lastTime = performance.now();
    let frameCount = 0;
    let lastFpsUpdate = performance.now();

    const loop = (timestamp: number) => {
      if (
        !isPaused &&
        videoRef.current &&
        canvasRef.current &&
        poseLandmarkerRef.current &&
        videoRef.current.readyState >= 2
      ) {
        const video = videoRef.current;
        const canvas = canvasRef.current;
        const ctx = canvas.getContext("2d");

        if (ctx) {
          canvas.width = video.videoWidth;
          canvas.height = video.videoHeight;

          // Détection des landmarks via MediaPipe
          const results = poseLandmarkerRef.current.detectForVideo(video, timestamp);

          // Nettoyage canvas
          ctx.clearRect(0, 0, canvas.width, canvas.height);

          let landmarks: Landmark[] | null = null;
          if (results.landmarks && results.landmarks.length > 0) {
            landmarks = results.landmarks[0];

            // Dessin du squelette néon
            ctx.lineWidth = 4;
            ctx.lineCap = "round";

            // Lignes de connexion
            ctx.strokeStyle = "#4ADE80"; // Vert émeraude
            for (const [startIdx, endIdx] of POSE_CONNECTIONS) {
              const p1 = landmarks[startIdx];
              const p2 = landmarks[endIdx];
              if (p1 && p2 && (p1.visibility || 1) > 0.4 && (p2.visibility || 1) > 0.4) {
                ctx.beginPath();
                ctx.moveTo(p1.x * canvas.width, p1.y * canvas.height);
                ctx.lineTo(p2.x * canvas.width, p2.y * canvas.height);
                ctx.stroke();
              }
            }

            // Points des articulations
            for (let i = 0; i < landmarks.length; i++) {
              const lm = landmarks[i];
              if ((lm.visibility || 1) > 0.4) {
                ctx.beginPath();
                ctx.arc(lm.x * canvas.width, lm.y * canvas.height, 5, 0, 2 * Math.PI);
                ctx.fillStyle = i >= 11 && i <= 16 ? "#60A5FA" : "#4ADE80"; // Bleu pour les bras, vert pour le corps
                ctx.fill();
                ctx.strokeStyle = "#FFFFFF";
                ctx.lineWidth = 1.5;
                ctx.stroke();
              }
            }
          }

          // Traitement par la machine à états de posture
          const evalResult = stateMachineRef.current.processFrame(landmarks);
          setEvaluation(evalResult);

          if (evalResult.feedbackType === "error" || evalResult.currentStage === "DOWN") {
            speakFeedback(evalResult.feedbackMessage);
          }
        }

        // Calcul FPS
        frameCount++;
        if (timestamp - lastFpsUpdate >= 1000) {
          setFps(Math.round((frameCount * 1000) / (timestamp - lastFpsUpdate)));
          frameCount = 0;
          lastFpsUpdate = timestamp;
        }
      }

      animationFrameIdRef.current = requestAnimationFrame(loop);
    };

    animationFrameIdRef.current = requestAnimationFrame(loop);

    return () => {
      if (animationFrameIdRef.current) {
        cancelAnimationFrame(animationFrameIdRef.current);
      }
    };
  }, [isPaused, speakFeedback]);

  // 5. Clôture de séance et envoi du bilan
  const handleFinishSession = async () => {
    if (animationFrameIdRef.current) {
      cancelAnimationFrame(animationFrameIdRef.current);
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
    }

    const errorsArray = Object.entries(evaluation.errorsCount).map(([type, count]) => ({
      type,
      count,
    }));

    try {
      const response = await coachApiService.saveSession({
        exerciseId: exercise.id,
        duration: secondsElapsed,
        totalReps: evaluation.totalReps,
        validReps: evaluation.validReps,
        accuracyScore: evaluation.accuracyScore,
        errors: errorsArray,
      });

      router.push(`/coach/summary/${response.id}`);
    } catch (err) {
      router.push("/coach");
    }
  };

  const formatTimer = (totalSeconds: number) => {
    const mins = Math.floor(totalSeconds / 60);
    const secs = totalSeconds % 60;
    return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-950 text-white flex flex-col justify-between overflow-hidden select-none">
      {/* Caméra & Canvas de Superposition */}
      <div className="absolute inset-0 z-0 flex items-center justify-center bg-black">
        <video
          ref={videoRef}
          playsInline
          muted
          autoPlay
          className="h-full w-full object-cover transform -scale-x-100"
          data-testid="coach-video-stream"
        />
        <canvas
          ref={canvasRef}
          className="absolute inset-0 h-full w-full object-cover pointer-events-none transform -scale-x-100 z-10"
          data-testid="coach-skeleton-canvas"
        />

        {/* Message d'erreur caméra si refus */}
        {cameraError && (
          <div className="absolute inset-0 z-30 flex flex-col items-center justify-center p-6 bg-slate-950/90 text-center gap-4">
            <CameraOff className="h-16 w-16 text-rose-500" />
            <h3 className="text-xl font-bold">{cameraError}</h3>
            <p className="text-sm text-slate-400 max-w-md">
              Pour utiliser le coach postural en temps réel, veuillez vérifier les autorisations
              caméra de votre navigateur.
            </p>
            <Button
              variant="outline"
              onClick={() => window.location.reload()}
              className="gap-2 text-white border-slate-700"
            >
              <RotateCcw className="h-4 w-4" />
              <span>Réessayer</span>
            </Button>
          </div>
        )}

        {/* Écran de chargement modèle */}
        {isModelLoading && (
          <div className="absolute inset-0 z-30 flex flex-col items-center justify-center p-6 bg-slate-950 text-center gap-4">
            <Sparkles className="h-12 w-12 text-coach animate-spin" />
            <p className="text-base font-bold">Chargement du modèle MediaPipe Pose...</p>
            <p className="text-xs text-slate-400">Accélération matérielle WebGL / GPU activée</p>
          </div>
        )}
      </div>

      {/* ======================================================== */}
      {/* 1. TOP HUD (Nom, Timer, FPS, Voice Toggle)               */}
      {/* ======================================================== */}
      <header className="relative z-20 p-4 sm:p-6 flex items-center justify-between gap-3">
        <div className="flex items-center gap-3 px-4 py-2 rounded-full bg-slate-900/80 backdrop-blur-md border border-slate-700/60 shadow-lg">
          <span className="h-2.5 w-2.5 rounded-full bg-emerald-400 animate-pulse" />
          <span className="font-bold text-sm sm:text-base">{exercise.name}</span>
          <span
            className="font-mono text-xs sm:text-sm text-slate-300 font-bold tabular-nums"
            data-testid="coach-session-timer"
          >
            {formatTimer(secondsElapsed)}
          </span>
        </div>

        <div className="flex items-center gap-2">
          {/* FPS Badge (Target >= 15 FPS) */}
          <span
            className={cn(
              "px-3 py-1.5 rounded-full backdrop-blur-md font-mono text-xs font-bold border",
              fps >= 15
                ? "bg-slate-900/80 text-emerald-400 border-slate-700/60"
                : "bg-amber-950/80 text-amber-400 border-amber-800"
            )}
            data-testid="coach-fps-counter"
          >
            {fps} FPS
          </span>

          {/* Voice Feedback Toggle */}
          <button
            type="button"
            onClick={() => setIsVoiceEnabled(!isVoiceEnabled)}
            className="p-2.5 rounded-full bg-slate-900/80 backdrop-blur-md border border-slate-700/60 hover:bg-slate-800 transition-colors"
            title={isVoiceEnabled ? "Désactiver la voix" : "Activer la voix"}
            aria-label={isVoiceEnabled ? "Désactiver le coach vocal" : "Activer le coach vocal"}
            data-testid="coach-voice-toggle"
          >
            {isVoiceEnabled ? (
              <Volume2 className="h-5 w-5 text-emerald-400" />
            ) : (
              <VolumeX className="h-5 w-5 text-slate-400" />
            )}
          </button>
        </div>
      </header>

      {/* ======================================================== */}
      {/* 2. CENTER HUD (Compteur géant & Badges d'angles)         */}
      {/* ======================================================== */}
      <main className="relative z-20 px-6 flex items-center justify-between pointer-events-none">
        {/* Compteur principal de répétitions ou de maintien */}
        <div
          className="p-5 sm:p-6 rounded-2xl bg-slate-900/85 backdrop-blur-md border border-slate-700/60 text-center shadow-2xl pointer-events-auto"
          data-testid="coach-rep-counter-container"
        >
          {exercise.isHoldExercise ? (
            <>
              <p
                className="font-black text-4xl sm:text-6xl text-emerald-400 tabular-nums"
                data-testid="coach-hold-timer"
              >
                {evaluation.holdSeconds}s
              </p>
              <p className="text-[11px] sm:text-xs text-slate-300 font-semibold uppercase tracking-wider mt-1">
                Gainage continu
              </p>
            </>
          ) : (
            <>
              <p
                className="font-black text-5xl sm:text-7xl text-emerald-400 tabular-nums"
                data-testid="coach-valid-reps"
              >
                {evaluation.validReps}
              </p>
              <p className="text-[11px] sm:text-xs text-slate-300 font-semibold uppercase tracking-wider mt-1">
                Répétition{evaluation.validReps > 1 ? "s" : ""} valide{evaluation.validReps > 1 ? "s" : ""}
              </p>
            </>
          )}
        </div>

        {/* Badges d'angles articulaires */}
        <div className="flex flex-col gap-2 pointer-events-auto">
          {Object.entries(evaluation.keyAngles).map(([name, deg]) => (
            <span
              key={name}
              className="px-3 py-1.5 rounded-xl bg-slate-900/80 backdrop-blur-md font-mono text-xs font-bold border border-slate-700/60 tabular-nums shadow-md"
              data-testid={`coach-angle-badge-${name.toLowerCase()}`}
            >
              {name} : {deg}°
            </span>
          ))}
        </div>
      </main>

      {/* ======================================================== */}
      {/* 3. BOTTOM HUD (Feedback Banner & One-Hand Large Buttons) */}
      {/* ======================================================== */}
      <footer className="relative z-20 p-4 sm:p-6 flex flex-col sm:flex-row items-center justify-between gap-4">
        {/* Bannière de feedback couleur */}
        <div
          className={cn(
            "w-full sm:w-auto px-5 py-3 rounded-xl font-bold text-sm sm:text-base shadow-2xl transition-all duration-300 text-center sm:text-left",
            evaluation.feedbackType === "success" && "bg-emerald-600 text-white shadow-emerald-950",
            evaluation.feedbackType === "warning" && "bg-amber-600 text-white shadow-amber-950",
            evaluation.feedbackType === "error" && "bg-rose-600 text-white shadow-rose-950",
            evaluation.feedbackType === "info" && "bg-blue-600 text-white shadow-blue-950"
          )}
          data-testid="coach-feedback-banner"
        >
          {evaluation.feedbackMessage}
        </div>

        {/* Boutons larges faciles d'accès à une main */}
        <div className="flex items-center gap-3 w-full sm:w-auto">
          <Button
            type="button"
            variant="outline"
            size="lg"
            onClick={() => setIsPaused(!isPaused)}
            className="flex-1 sm:flex-none h-14 px-8 rounded-xl bg-slate-900/90 border-slate-700 text-white font-bold gap-2 text-sm shadow-xl hover:bg-slate-800"
            data-testid="coach-pause-button"
          >
            {isPaused ? <Play className="h-5 w-5 fill-current" /> : <Pause className="h-5 w-5" />}
            <span>{isPaused ? "Reprendre" : "Pause"}</span>
          </Button>

          <Button
            type="button"
            variant="destructive"
            size="lg"
            onClick={handleFinishSession}
            className="flex-1 sm:flex-none h-14 px-8 rounded-xl font-bold gap-2 text-sm shadow-xl hover:bg-rose-700"
            data-testid="coach-finish-button"
          >
            <StopCircle className="h-5 w-5" />
            <span>Terminer</span>
          </Button>
        </div>
      </footer>
    </div>
  );
}

