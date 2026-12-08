"use client";

import * as React from "react";
import Link from "next/link";
import { Camera, CameraOff, History, Pause, Play, RotateCcw, Square, Wand2, AlertTriangle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import {
  coachMessages,
  exerciseName,
  FitMotionError,
  fitMotionService,
  FrameResult,
  WorkoutMetrics,
} from "@/services/fitmotion";
import { saveCoachSession, CoachSessionRecord } from "@/services/coach-history";

type Phase = "setup" | "running" | "finished";

const FRAME_WIDTH = 480;
const FRAME_INTERVAL_MS = 110; // ~9 images/s, cadence prévue par FitMotion

function formatDuration(totalSeconds: number) {
  const m = Math.floor(totalSeconds / 60);
  const s = Math.floor(totalSeconds % 60);
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

function mergeTotals(a: Record<string, number>, b: Record<string, number>) {
  const out = { ...a };
  for (const [key, value] of Object.entries(b)) {
    if (key === "unknown") continue;
    out[key] = (out[key] || 0) + value;
  }
  return out;
}

export default function CoachPage() {
  const videoRef = React.useRef<HTMLVideoElement>(null);
  const canvasRef = React.useRef<HTMLCanvasElement>(null);
  const streamRef = React.useRef<MediaStream | null>(null);
  const sessionRef = React.useRef<string | null>(null);
  const loopRef = React.useRef(false);
  const pausedRef = React.useRef(false);
  const startedAtRef = React.useRef<number>(0);
  const pausedMsRef = React.useRef(0);
  const pauseStartRef = React.useRef<number | null>(null);
  const postureRef = React.useRef({ ok: 0, total: 0 });
  const doneTotalsRef = React.useRef<Record<string, number>>({});

  const [phase, setPhase] = React.useState<Phase>("setup");
  const [paused, setPaused] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [serviceOk, setServiceOk] = React.useState<boolean | null>(null);
  const [supported, setSupported] = React.useState<string[]>([]);
  const [sets, setSets] = React.useState(3);
  const [targetReps, setTargetReps] = React.useState(12);
  const [restTimer, setRestTimer] = React.useState(60);
  const [manualExercise, setManualExercise] = React.useState<string | null>(null);
  const [showSkeleton, setShowSkeleton] = React.useState(false);
  const [frame, setFrame] = React.useState<FrameResult | null>(null);
  const [metrics, setMetrics] = React.useState<WorkoutMetrics | null>(null);
  const [elapsed, setElapsed] = React.useState(0);
  const [summary, setSummary] = React.useState<CoachSessionRecord | null>(null);
  const showSkeletonRef = React.useRef(showSkeleton);
  showSkeletonRef.current = showSkeleton;
  const manualRef = React.useRef(manualExercise);
  manualRef.current = manualExercise;

  // État du service FitMotion
  React.useEffect(() => {
    let cancelled = false;
    fitMotionService
      .health()
      .then((health) => {
        if (cancelled) return;
        setServiceOk(health.classifier_loaded);
        setSupported(health.supported_exercises.filter((id) => id !== "unknown"));
        if (!health.classifier_loaded) {
          setError("FitMotion est lancé mais son modèle n'est pas chargé : " + (health.classifier_error || "voir la console du service."));
        }
      })
      .catch((e: Error) => {
        if (cancelled) return;
        setServiceOk(false);
        setError(e.message);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  // Chronomètre
  React.useEffect(() => {
    if (phase !== "running") return;
    const id = setInterval(() => {
      const pausedMs = pausedMsRef.current + (pauseStartRef.current ? Date.now() - pauseStartRef.current : 0);
      setElapsed((Date.now() - startedAtRef.current - pausedMs) / 1000);
    }, 500);
    return () => clearInterval(id);
  }, [phase]);

  const stopCamera = React.useCallback(() => {
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
  }, []);

  // Nettoyage en quittant la page
  React.useEffect(() => {
    return () => {
      loopRef.current = false;
      stopCamera();
      if (sessionRef.current) fitMotionService.end(sessionRef.current).catch(() => undefined);
    };
  }, [stopCamera]);

  const captureFrame = (): string | null => {
    const video = videoRef.current;
    const canvas = canvasRef.current;
    if (!video || !canvas || !video.videoWidth) return null;
    const ratio = video.videoHeight / video.videoWidth;
    canvas.width = FRAME_WIDTH;
    canvas.height = Math.round(FRAME_WIDTH * ratio);
    const ctx = canvas.getContext("2d");
    if (!ctx) return null;
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    return canvas.toDataURL("image/jpeg", 0.72);
  };

  const runLoop = async () => {
    loopRef.current = true;
    let failures = 0;
    while (loopRef.current) {
      const started = performance.now();
      if (!pausedRef.current && sessionRef.current) {
        const image = captureFrame();
        if (image) {
          try {
            const result = await fitMotionService.frame(sessionRef.current, image, showSkeletonRef.current);
            failures = 0;
            setFrame(result);
            setMetrics(result.metrics);
            if (result.pose_detected && result.form_feedback?.supported) {
              postureRef.current.total += 1;
              if (result.form_feedback.posture_valid) postureRef.current.ok += 1;
            }
            if (result.metrics.session_complete) {
              loopRef.current = false;
              void finish();
              return;
            }
          } catch (e) {
            failures += 1;
            if (failures >= 5) {
              loopRef.current = false;
              setError((e as Error).message);
              return;
            }
          }
        }
      }
      const wait = FRAME_INTERVAL_MS - (performance.now() - started);
      if (wait > 0) await new Promise((r) => setTimeout(r, wait));
    }
  };

  const openSession = async (exercise: string | null) => {
    const started = await fitMotionService.start({ exercise, sets, targetReps, restTimer });
    sessionRef.current = started.session_id;
    setMetrics(started.metrics);
    setFrame(null);
    if (started.supported_exercises?.length) {
      setSupported(started.supported_exercises.filter((id) => id !== "unknown"));
    }
  };

  const start = async () => {
    setError(null);
    setSummary(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 960 }, height: { ideal: 720 }, facingMode: "user" },
        audio: false,
      });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play();
      }
    } catch {
      setError("Impossible d'accéder à la caméra. Autorisez-la dans le navigateur puis réessayez.");
      return;
    }
    try {
      doneTotalsRef.current = {};
      postureRef.current = { ok: 0, total: 0 };
      pausedMsRef.current = 0;
      pauseStartRef.current = null;
      pausedRef.current = false;
      setPaused(false);
      await openSession(manualExercise);
      startedAtRef.current = Date.now();
      setElapsed(0);
      setPhase("running");
      void runLoop();
    } catch (e) {
      stopCamera();
      setError(e instanceof FitMotionError ? e.message : "Impossible de démarrer la séance.");
    }
  };

  /** Changer d'exercice (null = revenir à la détection automatique) */
  const switchExercise = async (exercise: string | null) => {
    setManualExercise(exercise);
    if (phase !== "running" || !sessionRef.current) return;
    const previous = sessionRef.current;
    sessionRef.current = null;
    try {
      const ended = await fitMotionService.end(previous);
      doneTotalsRef.current = mergeTotals(doneTotalsRef.current, ended.metrics.exercise_totals);
      await openSession(exercise);
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const togglePause = () => {
    const next = !pausedRef.current;
    pausedRef.current = next;
    setPaused(next);
    if (next) pauseStartRef.current = Date.now();
    else if (pauseStartRef.current) {
      pausedMsRef.current += Date.now() - pauseStartRef.current;
      pauseStartRef.current = null;
    }
  };

  const finish = async () => {
    loopRef.current = false;
    const id = sessionRef.current;
    sessionRef.current = null;
    let totals = doneTotalsRef.current;
    let lastMetrics = metrics;
    if (id) {
      try {
        const ended = await fitMotionService.end(id);
        totals = mergeTotals(totals, ended.metrics.exercise_totals);
        lastMetrics = ended.metrics;
      } catch {
        /* on garde les dernières valeurs connues */
      }
    }
    stopCamera();
    const posture = postureRef.current;
    const record: CoachSessionRecord = {
      id: "s-" + Date.now(),
      date: new Date().toISOString(),
      durationSeconds: Math.round(elapsedNow()),
      totalReps: Object.values(totals).reduce((a, b) => a + b, 0),
      sets: lastMetrics?.sets ?? sets,
      targetReps: lastMetrics?.target_reps ?? targetReps,
      mode: manualRef.current ? "manual" : "auto",
      exercises: totals,
      postureScore: posture.total ? Math.round((posture.ok / posture.total) * 100) : null,
    };
    if (record.totalReps > 0 || record.durationSeconds > 10) saveCoachSession(record);
    setSummary(record);
    setPhase("finished");
  };

  const elapsedNow = () => {
    const pausedMs = pausedMsRef.current + (pauseStartRef.current ? Date.now() - pauseStartRef.current : 0);
    return (Date.now() - startedAtRef.current - pausedMs) / 1000;
  };

  const detected = metrics?.exercise ?? frame?.classification.exercise ?? null;
  const confidence = frame?.classification.confidence ?? 0;
  const tips = frame?.form_feedback?.feedback?.length ? frame.form_feedback.feedback : coachMessages(frame?.feedback);
  const resting = (metrics?.rest_remaining ?? 0) > 0;
  const repsProgress = metrics ? Math.min(100, (metrics.completed_reps / Math.max(1, metrics.target_reps)) * 100) : 0;

  return (
    <div className="flex flex-col gap-6">
      {/* En-tête */}
      <header className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="font-display text-3xl font-bold tracking-tight sm:text-4xl">Coach virtuel</h1>
          <span className="inline-flex items-center gap-2 rounded-full bg-ink-900 px-3 py-1.5 text-xs font-semibold text-lime-400 dark:bg-lime-400 dark:text-ink-900">
            <span className="h-2 w-2 rounded-full bg-lime-400 dark:bg-ink-900" />
            {manualExercise ? `Manuel · ${exerciseName(manualExercise)}` : "Détection automatique"}
          </span>
        </div>
        <div className="flex flex-wrap gap-2">
          {phase === "running" ? (
            <>
              <Button variant="outline" onClick={togglePause}>
                {paused ? <Play className="mr-2 h-4 w-4" /> : <Pause className="mr-2 h-4 w-4" />}
                {paused ? "Reprendre" : "Pause"}
              </Button>
              <Button onClick={() => void finish()}>
                <Square className="mr-2 h-4 w-4" />
                Terminer la séance
              </Button>
            </>
          ) : (
            <Link
              href="/coach/history"
              className="inline-flex h-11 items-center rounded-full border border-input bg-card px-5 text-sm font-semibold hover:bg-muted"
            >
              <History className="mr-2 h-4 w-4" />
              Historique
            </Link>
          )}
        </div>
      </header>

      {error && (
        <div role="alert" className="flex items-start gap-3 rounded-2xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-900 dark:border-amber-500/40 dark:bg-amber-500/10 dark:text-amber-200">
          <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0" />
          <div>
            <p className="font-semibold">Le coach ne peut pas fonctionner pour l&apos;instant</p>
            <p className="mt-1">{error}</p>
          </div>
        </div>
      )}

      <section className="flex flex-col gap-5 lg:flex-row">
        {/* Caméra */}
        <div className="relative min-h-[360px] flex-1 overflow-hidden rounded-3xl bg-ink-900 lg:min-h-[560px]">
          <video
            ref={videoRef}
            muted
            playsInline
            className={cn(
              "absolute inset-0 h-full w-full -scale-x-100 object-cover",
              phase !== "running" && "hidden",
              showSkeleton && frame?.annotated_frame && "opacity-0"
            )}
          />
          {showSkeleton && frame?.annotated_frame && phase === "running" && (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={frame.annotated_frame}
              alt="Squelette détecté par FitMotion"
              className="absolute inset-0 h-full w-full -scale-x-100 object-cover"
            />
          )}
          <canvas ref={canvasRef} className="hidden" />

          {phase === "running" ? (
            <>
              <div className="absolute left-4 top-4 rounded-2xl bg-white/95 px-4 py-3 text-ink-900 shadow-sm">
                <p className="text-[11px] font-semibold uppercase tracking-wide text-ink-500">
                  {manualExercise ? "Exercice choisi" : "Exercice détecté"}
                </p>
                <p className="font-display text-xl font-bold">
                  {exerciseName(detected)}
                  {!manualExercise && detected && detected !== "unknown" && confidence > 0 && (
                    <span className="ml-2 text-sm text-lime-700">{Math.round(confidence * 100)} %</span>
                  )}
                </p>
              </div>
              <div className="absolute right-4 top-4 flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setShowSkeleton((v) => !v)}
                  className={cn(
                    "rounded-full px-3 py-2 text-xs font-semibold",
                    showSkeleton ? "bg-lime-400 text-ink-900" : "bg-ink-900/75 text-white"
                  )}
                  aria-pressed={showSkeleton}
                >
                  Squelette
                </button>
                <span className="rounded-full bg-ink-900/75 px-3 py-2 text-sm tabular-nums text-white">
                  {formatDuration(elapsed)}
                </span>
              </div>
              {!frame?.pose_detected && !paused && (
                <div className="absolute inset-x-0 top-1/2 mx-auto w-fit -translate-y-1/2 rounded-full bg-ink-900/80 px-4 py-2 text-sm text-white">
                  Placez-vous en entier dans le cadre
                </div>
              )}
              {paused && (
                <div className="absolute inset-0 flex items-center justify-center bg-ink-900/60">
                  <span className="rounded-full bg-white px-5 py-2 font-semibold text-ink-900">En pause</span>
                </div>
              )}
              <div
                className={cn(
                  "absolute inset-x-4 bottom-4 rounded-2xl px-4 py-3 text-sm font-semibold",
                  resting ? "bg-white text-ink-900" : "bg-lime-400 text-ink-900"
                )}
                role="status"
              >
                {resting
                  ? `Repos : ${metrics?.rest_remaining} s avant la série suivante`
                  : tips[0] ?? (detected && detected !== "unknown" ? "Bonne exécution, continuez !" : "Commencez votre exercice, il sera reconnu automatiquement.")}
              </div>
            </>
          ) : phase === "finished" && summary ? (
            <SessionSummary record={summary} onRestart={() => setPhase("setup")} />
          ) : (
            <div className="flex h-full min-h-[360px] flex-col items-center justify-center gap-4 p-8 text-center text-white lg:min-h-[560px]">
              <span className="flex h-16 w-16 items-center justify-center rounded-2xl bg-lime-400 text-ink-900">
                {serviceOk === false ? <CameraOff className="h-8 w-8" /> : <Camera className="h-8 w-8" />}
              </span>
              <h2 className="font-display text-2xl font-bold">Prêt à vous entraîner ?</h2>
              <p className="max-w-md text-sm text-ink-300">
                Placez la caméra à 2 ou 3 mètres, entrez en entier dans le cadre et commencez : l&apos;exercice est
                reconnu et les répétitions comptées automatiquement.
              </p>
              <Button variant="secondary" size="lg" onClick={() => void start()} disabled={serviceOk === false}>
                Démarrer la séance
              </Button>
              <p className="text-xs text-ink-400">
                {serviceOk === null
                  ? "Connexion au coach…"
                  : serviceOk
                    ? "Coach connecté · les images restent sur votre ordinateur"
                    : "Coach indisponible"}
              </p>
            </div>
          )}
        </div>

        {/* Panneau latéral */}
        <aside className="flex w-full flex-col gap-4 lg:w-80">
          <div className="rounded-3xl bg-ink-900 p-6 text-white">
            <p className="text-sm text-ink-300">
              Répétitions · série {metrics?.current_set ?? 1} / {metrics?.sets ?? sets}
            </p>
            <p className="mt-1 font-display text-7xl font-bold leading-none tabular-nums">
              {metrics?.completed_reps ?? 0}
              <span className="text-3xl text-ink-500"> / {metrics?.target_reps ?? targetReps}</span>
            </p>
            <div className="mt-4 h-2 rounded-full bg-ink-700">
              <div className="h-2 rounded-full bg-lime-400 transition-all" style={{ width: `${repsProgress}%` }} />
            </div>
            <p className="mt-3 text-xs text-ink-400">Total de la séance : {metrics?.total_reps ?? 0} répétitions</p>
          </div>

          {phase === "setup" && (
            <div className="rounded-3xl border border-border bg-card p-5">
              <h2 className="font-display text-base font-bold">Réglages de la séance</h2>
              <div className="mt-4 grid grid-cols-3 gap-3">
                <NumberField label="Séries" value={sets} min={1} max={20} onChange={setSets} />
                <NumberField label="Répétitions" value={targetReps} min={1} max={100} onChange={setTargetReps} />
                <NumberField label="Repos (s)" value={restTimer} min={0} max={600} step={15} onChange={setRestTimer} />
              </div>
            </div>
          )}

          {phase === "running" && (
            <div className="rounded-3xl border border-border bg-card p-5">
              <h2 className="font-display text-base font-bold">Posture</h2>
              {frame?.form_feedback?.supported ? (
                <ul className="mt-3 space-y-2 text-sm">
                  {frame.form_feedback.feedback.length === 0 ? (
                    <li className="flex justify-between">
                      <span>Exécution</span>
                      <b className="text-lime-700 dark:text-lime-400">Correcte</b>
                    </li>
                  ) : (
                    frame.form_feedback.feedback.map((tip) => (
                      <li key={tip} className="flex gap-2">
                        <span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-amber-500" />
                        <span>{tip}</span>
                      </li>
                    ))
                  )}
                </ul>
              ) : (
                <p className="mt-2 text-sm text-muted-foreground">Les conseils apparaissent une fois l&apos;exercice reconnu.</p>
              )}
            </div>
          )}

          <div className="rounded-3xl border border-border bg-card p-5">
            <h2 className="font-display text-base font-bold">
              {manualExercise ? "Exercice choisi manuellement" : "Mauvais exercice ?"}
            </h2>
            <p className="mt-1 text-sm text-muted-foreground">
              {manualExercise
                ? "La détection automatique est désactivée."
                : "Si la détection se trompe, choisissez-le vous-même."}
            </p>
            <div className="mt-3 flex flex-wrap gap-2">
              {(supported.length ? supported : ["squat", "push_up", "biceps_curl", "shoulder_press", "deadlift"]).map((id) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => void switchExercise(manualExercise === id ? null : id)}
                  aria-pressed={manualExercise === id}
                  className={cn(
                    "rounded-full border px-3 py-2 text-sm font-medium transition-colors",
                    manualExercise === id
                      ? "border-ink-900 bg-ink-900 text-white dark:border-lime-400 dark:bg-lime-400 dark:text-ink-900"
                      : "border-input bg-card hover:bg-muted"
                  )}
                >
                  {exerciseName(id)}
                </button>
              ))}
            </div>
            {manualExercise && (
              <button
                type="button"
                onClick={() => void switchExercise(null)}
                className="mt-3 inline-flex items-center gap-2 text-sm font-semibold underline decoration-lime-500 decoration-2 underline-offset-4"
              >
                <Wand2 className="h-4 w-4" />
                Revenir à la détection automatique
              </button>
            )}
          </div>
        </aside>
      </section>
    </div>
  );
}

function NumberField({
  label,
  value,
  min,
  max,
  step = 1,
  onChange,
}: {
  label: string;
  value: number;
  min: number;
  max: number;
  step?: number;
  onChange: (v: number) => void;
}) {
  const id = React.useId();
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="text-xs font-medium text-muted-foreground">
        {label}
      </label>
      <input
        id={id}
        type="number"
        inputMode="numeric"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => {
          const n = Number(e.target.value);
          if (Number.isFinite(n)) onChange(Math.min(max, Math.max(min, Math.round(n))));
        }}
        className="h-11 w-full rounded-xl border border-input bg-card px-3 text-base font-semibold tabular-nums focus:outline-none focus:ring-2 focus:ring-ring"
      />
    </div>
  );
}

function SessionSummary({ record, onRestart }: { record: CoachSessionRecord; onRestart: () => void }) {
  const entries = Object.entries(record.exercises).filter(([, reps]) => reps > 0);
  return (
    <div className="flex h-full min-h-[360px] flex-col justify-center gap-6 p-8 text-white lg:min-h-[560px]">
      <div>
        <span className="rounded-full bg-lime-400 px-3 py-1 text-xs font-semibold text-ink-900">Séance terminée</span>
        <h2 className="mt-4 font-display text-4xl font-bold">
          {record.totalReps} <span className="text-xl text-ink-300">répétitions</span>
        </h2>
        <p className="mt-1 text-sm text-ink-300">
          Durée {formatDuration(record.durationSeconds)}
          {record.postureScore !== null && ` · posture correcte ${record.postureScore} % du temps`}
        </p>
      </div>
      {entries.length > 0 ? (
        <ul className="flex flex-wrap gap-2">
          {entries.map(([id, reps]) => (
            <li key={id} className="rounded-full bg-ink-700 px-4 py-2 text-sm">
              {exerciseName(id)} · <b>{reps}</b>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-sm text-ink-300">Aucune répétition n&apos;a été comptée pendant cette séance.</p>
      )}
      <div className="flex flex-wrap gap-3">
        <Button variant="secondary" onClick={onRestart}>
          <RotateCcw className="mr-2 h-4 w-4" />
          Nouvelle séance
        </Button>
        <Link
          href="/coach/history"
          className="inline-flex h-11 items-center rounded-full border border-ink-600 px-5 text-sm font-semibold text-white hover:bg-ink-800"
        >
          Voir l&apos;historique
        </Link>
      </div>
    </div>
  );
}
