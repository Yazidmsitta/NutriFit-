/**
 * Client du service FitMotion (coach virtuel).
 * Le navigateur parle directement à FitMotion, sans passer par le backend Spring.
 * Adresse : NEXT_PUBLIC_FITMOTION_URL (par défaut http://localhost:8000).
 */

export const FITMOTION_URL = (process.env.NEXT_PUBLIC_FITMOTION_URL || "http://localhost:8000").replace(/\/$/, "");

export interface WorkoutMetrics {
  exercise: string | null;
  sets: number;
  target_reps: number;
  completed_reps: number;
  current_set: number;
  rest_timer: number;
  rest_remaining: number;
  total_reps: number;
  active: boolean;
  session_complete: boolean;
  exercise_totals: Record<string, number>;
}

export interface Classification {
  exercise: string | null;
  confidence: number;
  raw_label: string | null;
  ready: boolean;
  stable_prediction: boolean;
  message: string | null;
}

export interface FormFeedback {
  exercise: string | null;
  supported: boolean;
  posture_valid: boolean;
  errors: string[];
  feedback: string[];
  angles: Record<string, number>;
}

export interface FrameResult {
  session_id: string;
  pose_detected: boolean;
  classification: Classification;
  metrics: WorkoutMetrics;
  feedback: string[];
  form_feedback: FormFeedback | null;
  annotated_frame: string | null;
}

export interface FitMotionHealth {
  status: string;
  classifier_loaded: boolean;
  model_version: string;
  num_classes: number;
  supported_exercises: string[];
  classifier_error?: string;
}

export interface StartOptions {
  exercise?: string | null;
  sets: number;
  targetReps: number;
  restTimer: number;
}

/** Noms français des exercices reconnus par FitMotion */
export const EXERCISE_NAMES: Record<string, string> = {
  squat: "Squat",
  push_up: "Pompes",
  biceps_curl: "Curl biceps",
  barbell_biceps_curl: "Curl biceps",
  shoulder_press: "Développé épaules",
  deadlift: "Soulevé de terre",
  pull_up: "Tractions",
  bench_press: "Développé couché",
};

export function exerciseName(id: string | null | undefined): string {
  if (!id || id === "unknown") return "Analyse du mouvement…";
  return EXERCISE_NAMES[id] ?? id.replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase());
}

export class FitMotionError extends Error {
  constructor(message: string, public status?: number) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit, timeoutMs = 10000): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(`${FITMOTION_URL}${path}`, {
      ...init,
      signal: controller.signal,
      headers: { "Content-Type": "application/json", Accept: "application/json", ...(init?.headers || {}) },
    });
    if (!response.ok) {
      let detail = `Erreur ${response.status}`;
      try {
        const body = await response.json();
        if (typeof body?.detail === "string") detail = body.detail;
      } catch {
        /* réponse sans JSON */
      }
      throw new FitMotionError(detail, response.status);
    }
    return (await response.json()) as T;
  } catch (error) {
    if (error instanceof FitMotionError) throw error;
    throw new FitMotionError(
      "Le coach virtuel (FitMotion) ne répond pas. Vérifiez qu'il est lancé sur " + FITMOTION_URL + "."
    );
  } finally {
    clearTimeout(timer);
  }
}

export const fitMotionService = {
  health: () => request<FitMotionHealth>("/api/health", undefined, 5000),

  start: (options: StartOptions) =>
    request<{ session_id: string; metrics: WorkoutMetrics; supported_exercises: string[] }>(
      "/api/session/start",
      {
        method: "POST",
        body: JSON.stringify({
          exercise: options.exercise ?? null,
          auto_detect: !options.exercise,
          sets: options.sets,
          target_reps: options.targetReps,
          rest_timer: options.restTimer,
        }),
      }
    ),

  frame: (sessionId: string, image: string, annotated = false) =>
    request<FrameResult>("/api/frame", {
      method: "POST",
      body: JSON.stringify({ session_id: sessionId, image, return_annotated_frame: annotated }),
    }),

  end: (sessionId: string) =>
    request<{ session_id: string; metrics: WorkoutMetrics; duration_seconds: number }>("/api/session/end", {
      method: "POST",
      body: JSON.stringify({ session_id: sessionId }),
    }),
};

/* Une partie des messages de FitMotion est en anglais, et certains sont des
   traces de test internes (« Test Penn … »). On traduit les premiers et on
   masque les seconds pour n'afficher que des conseils utiles. */
const TRANSLATIONS: [RegExp, (m: RegExpMatchArray) => string][] = [
  [/^No pose detected/i, () => "Aucune personne détectée : placez-vous en entier dans le cadre."],
  [/^Rep counted for (\w+)/i, (m) => `Répétition comptée · ${exerciseName(m[1])}`],
  [/^Exercise not yet recognized/i, () => "Mouvement pas encore reconnu, continuez l'exercice."],
  [/^Waiting for exercise classification/i, () => "Analyse du mouvement en cours…"],
  [/^Collecting (pose )?frames/i, () => "Analyse du mouvement en cours…"],
  [/^Squat confirme/i, () => "Squat confirmé par le mouvement des genoux."],
  [/^Deadlift confirme/i, () => "Soulevé de terre confirmé par la charnière de hanches."],
  [/^Pull-up confirme/i, () => "Tractions confirmées. Comptage activé."],
];
const INTERNAL = /^(Test Penn|Conflit Core|Comptage shoulder press suspendu)/i;

export function coachMessages(messages: string[] | undefined | null): string[] {
  const out: string[] = [];
  for (const raw of messages ?? []) {
    if (INTERNAL.test(raw)) continue;
    const rule = TRANSLATIONS.find(([re]) => re.test(raw));
    const text = rule ? rule[1](raw.match(rule[0])!) : raw;
    if (!out.includes(text)) out.push(text);
  }
  return out;
}
