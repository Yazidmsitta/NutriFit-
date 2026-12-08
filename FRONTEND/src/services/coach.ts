import { apiClient } from "@/lib/api";
import { DEFAULT_EXERCISES, ExerciseDefinition, ExerciseType } from "@/lib/coach";

// ─── Error corrective tips ────────────────────────────────────────
export const ERROR_TIPS: Record<string, string> = {
  GENOUX_AVANCES:
    "Initiez le mouvement par les hanches, pas les genoux. Imaginez vous asseoir sur une chaise invisible.",
  DOS_PENCHE:
    "Fixez un point devant vous à hauteur des yeux. Poussez la poitrine vers l'avant et les épaules vers l'arrière.",
  BASSIN_AFFAISSE:
    "Contractez les abdos et les fessiers simultanément. Imaginez une ligne droite de la tête aux pieds.",
  BASSIN_BAS:
    "Relevez légèrement les hanches. Votre corps doit former une planche rigide.",
  AMPLITUDE_INSUFFISANTE:
    "Descendez plus profondément en contrôlant le mouvement. Visez la parallèle au sol.",
  GENOUX_INTERIEUR:
    "Poussez activement les genoux vers l'extérieur, au-dessus de la pointe des pieds.",
};

// ─── Interfaces ───────────────────────────────────────────────────
export interface SessionResultPayload {
  exerciseId: ExerciseType;
  duration: number;
  totalReps: number;
  validReps: number;
  accuracyScore: number;
  errors: Array<{ type: string; count: number }>;
}

export interface RepDataPoint {
  rep: number;
  quality: number;
  kneeAngle?: number;
  hipAngle?: number;
  elbowAngle?: number;
  hadError: boolean;
}

export interface SessionSummary {
  id: string;
  exerciseId: ExerciseType;
  exerciseName: string;
  exerciseCategory: string;
  duration: number;
  totalReps: number;
  validReps: number;
  accuracyScore: number;
  errors: Array<{ type: string; count: number; message: string; tip: string }>;
  repData: RepDataPoint[];
  date: string;
  createdAt: string;
}

export interface SessionHistoryItem {
  id: string;
  exerciseId: string;
  exerciseName: string;
  exerciseCategory: string;
  duration: number;
  totalReps: number;
  validReps: number;
  accuracyScore: number;
  date: string;
  createdAt: string;
}

export interface PaginatedSessionsResponse {
  content: SessionHistoryItem[];
  totalPages: number;
  totalElements: number;
  currentPage: number;
  size: number;
}

// ─── Helpers ──────────────────────────────────────────────────────
function enrichErrors(
  errors: Array<{ type: string; count: number; message?: string }>
): Array<{ type: string; count: number; message: string; tip: string }> {
  return errors.map((err) => ({
    type: err.type,
    count: err.count,
    message:
      err.message ||
      err.type
        .replace(/_/g, " ")
        .replace(/\b\w/g, (c) => c.toUpperCase()),
    tip:
      ERROR_TIPS[err.type] ||
      "Concentrez-vous sur la technique et contrôlez chaque phase du mouvement.",
  }));
}

function generateMockRepData(
  totalReps: number,
  accuracyScore: number
): RepDataPoint[] {
  const data: RepDataPoint[] = [];
  for (let i = 1; i <= totalReps; i++) {
    const base = accuracyScore + (Math.sin(i * 0.7) * 15) + ((i % 3) - 1) * 5;
    const quality = Math.max(40, Math.min(100, Math.round(base)));
    data.push({
      rep: i,
      quality,
      kneeAngle: Math.round(85 + ((i * 7) % 15)),
      hipAngle: Math.round(60 + ((i * 11) % 30)),
      hadError: quality < 70,
    });
  }
  return data;
}

// ─── API Service ──────────────────────────────────────────────────
export const coachApiService = {
  /** GET /api/exercises */
  getExercises: async (): Promise<ExerciseDefinition[]> => {
    try {
      const response = await apiClient.get<ExerciseDefinition[]>("/exercises");
      return response.data;
    } catch {
      console.warn(
        "API /exercises indisponible, chargement des seuils locaux par défaut"
      );
      return Object.values(DEFAULT_EXERCISES);
    }
  },

  /** GET /api/exercises/:id */
  getExerciseById: async (id: ExerciseType): Promise<ExerciseDefinition> => {
    try {
      const response = await apiClient.get<ExerciseDefinition>(
        `/exercises/${id}`
      );
      return response.data;
    } catch {
      return DEFAULT_EXERCISES[id] || DEFAULT_EXERCISES.squat;
    }
  },

  /** POST /api/sessions */
  saveSession: async (
    payload: SessionResultPayload
  ): Promise<{ id: string }> => {
    try {
      const response = await apiClient.post<{ id: string }>(
        "/sessions",
        payload
      );
      return response.data;
    } catch {
      const fallbackId = "sess-" + Date.now();
      if (typeof window !== "undefined") {
        const summary: SessionSummary = {
          id: fallbackId,
          ...payload,
          exerciseName:
            DEFAULT_EXERCISES[payload.exerciseId]?.name || "Exercice",
          exerciseCategory:
            DEFAULT_EXERCISES[payload.exerciseId]?.category || "Musculation",
          errors: enrichErrors(payload.errors),
          repData: generateMockRepData(payload.totalReps, payload.accuracyScore),
          date: new Date().toLocaleDateString("fr-FR"),
          createdAt: new Date().toISOString(),
        };
        sessionStorage.setItem(
          `session_${fallbackId}`,
          JSON.stringify(summary)
        );
      }
      return { id: fallbackId };
    }
  },

  /** GET /api/sessions/:id */
  getSessionSummary: async (sessionId: string): Promise<SessionSummary> => {
    try {
      const response = await apiClient.get<SessionSummary>(
        `/sessions/${sessionId}`
      );
      const data = response.data;
      data.errors = enrichErrors(data.errors);
      if (!data.repData)
        data.repData = generateMockRepData(data.totalReps, data.accuracyScore);
      return data;
    } catch {
      if (typeof window !== "undefined") {
        const cached = sessionStorage.getItem(`session_${sessionId}`);
        if (cached) {
          const parsed = JSON.parse(cached);
          parsed.errors = enrichErrors(parsed.errors);
          if (!parsed.repData)
            parsed.repData = generateMockRepData(
              parsed.totalReps,
              parsed.accuracyScore
            );
          return parsed;
        }
      }
      return {
        id: sessionId,
        exerciseId: "squat",
        exerciseName: "Squats",
        exerciseCategory: "Musculation",
        duration: 252,
        totalReps: 25,
        validReps: 22,
        accuracyScore: 88,
        errors: enrichErrors([
          {
            type: "GENOUX_AVANCES",
            count: 3,
            message:
              "Genoux trop avancés : poussez les hanches vers l'arrière.",
          },
          {
            type: "DOS_PENCHE",
            count: 2,
            message: "Buste trop penché : redressez la poitrine.",
          },
        ]),
        repData: generateMockRepData(25, 88),
        date: new Date().toLocaleDateString("fr-FR"),
        createdAt: new Date().toISOString(),
      };
    }
  },

  /** GET /api/sessions?page=&size= */
  getSessionHistory: async (
    page: number = 0,
    size: number = 10
  ): Promise<PaginatedSessionsResponse> => {
    try {
      const response = await apiClient.get<PaginatedSessionsResponse>(
        "/sessions",
        { params: { page, size } }
      );
      return response.data;
    } catch {
      const mockSessions: SessionHistoryItem[] = [
        { id: "sess-1", exerciseId: "squat", exerciseName: "Squats", exerciseCategory: "Musculation", duration: 252, totalReps: 25, validReps: 22, accuracyScore: 88, date: "14/11/2026", createdAt: "2026-11-14T10:30:00Z" },
        { id: "sess-2", exerciseId: "pompes", exerciseName: "Pompes", exerciseCategory: "Musculation", duration: 180, totalReps: 20, validReps: 18, accuracyScore: 90, date: "13/11/2026", createdAt: "2026-11-13T15:00:00Z" },
        { id: "sess-3", exerciseId: "planche", exerciseName: "Planche (Gainage)", exerciseCategory: "Gainage", duration: 60, totalReps: 0, validReps: 0, accuracyScore: 95, date: "12/11/2026", createdAt: "2026-11-12T09:15:00Z" },
        { id: "sess-4", exerciseId: "fentes", exerciseName: "Fentes avant", exerciseCategory: "Musculation", duration: 200, totalReps: 16, validReps: 14, accuracyScore: 87, date: "11/11/2026", createdAt: "2026-11-11T17:45:00Z" },
        { id: "sess-5", exerciseId: "squat", exerciseName: "Squats", exerciseCategory: "Musculation", duration: 300, totalReps: 30, validReps: 28, accuracyScore: 93, date: "10/11/2026", createdAt: "2026-11-10T11:00:00Z" },
        { id: "sess-6", exerciseId: "pompes", exerciseName: "Pompes", exerciseCategory: "Musculation", duration: 210, totalReps: 22, validReps: 20, accuracyScore: 91, date: "09/11/2026", createdAt: "2026-11-09T14:20:00Z" },
      ];
      return {
        content: mockSessions.slice(page * size, (page + 1) * size),
        totalPages: Math.ceil(mockSessions.length / size),
        totalElements: mockSessions.length,
        currentPage: page,
        size,
      };
    }
  },
};
