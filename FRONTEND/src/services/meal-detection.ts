/**
 * Client du service de détection de repas (DETECTION_REPAS).
 * Le navigateur parle directement au service Python, sans passer par le backend Spring.
 * Adresse : NEXT_PUBLIC_MEAL_API_URL (par défaut http://localhost:8001).
 */

export const MEAL_API_URL = (process.env.NEXT_PUBLIC_MEAL_API_URL || "http://localhost:8001").replace(/\/$/, "");

export interface Nutrients {
  kcal: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
}

export interface Alternative {
  class_id: number;
  name: string;
  name_fr: string;
  score: number;
}

export interface Portion {
  key: string;
  keys: string[];
  manual: boolean;
  class_id: number;
  name: string;
  name_fr: string;
  origin_name: string | null;
  score: number | null;
  needs_review: boolean;
  served: boolean;
  food_code: string | null;
  reference_label: string | null;
  grams: number | null;
  weight_source: "estimated" | "user_entered" | "foodcnn_area_share" | null;
  status: "calculated" | "not_consumed" | "missing_reference" | "missing_weight";
  nutrients: Nutrients | null;
  hypothesis: string | null;
  area_cm2: number | null;
  alternatives: Alternative[];
}

export interface Analysis {
  job_id: string;
  status: "complete" | "partial" | "uncertain";
  complete: boolean;
  totals: Nutrients | null;
  warnings: string[];
  mass: { grams?: number; device?: string; error?: string };
  calibration: string;
  marker_detected: boolean;
  recognition_profile: string;
  device: string | null;
  preview_url: string;
  portions: Portion[];
}

export interface CatalogFood {
  code: string;
  label: string;
  per_100g: Nutrients;
}

export interface CatalogClass {
  id: number;
  name: string;
  name_fr: string;
  suggested_food: string | null;
}

export interface Catalog {
  source: string;
  doi: string;
  foods: CatalogFood[];
  classes: CatalogClass[];
}

export interface MealHealth {
  status: string;
  ready: boolean;
  missing_weights: string[];
  foodcnn_available: boolean;
  device: string;
  recognition_profile: string;
}

export interface Corrections {
  portions: { key: string; class_id: number | null; food_code: string | null; grams: number | null }[];
  manual: { class_id: number; food_code: string | null; grams: number | null }[];
  use_marker: boolean;
}

export interface ManualResult {
  complete: boolean;
  totals: Nutrients | null;
  rows: {
    name: string;
    food_code: string | null;
    reference_label: string | null;
    grams: number | null;
    status: Portion["status"];
    nutrients: Nutrients | null;
  }[];
}

export class MealApiError extends Error {
  constructor(message: string, public status?: number) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit, timeoutMs = 15000): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(`${MEAL_API_URL}${path}`, { ...init, signal: controller.signal });
    if (!response.ok) {
      let detail = `Erreur ${response.status}`;
      try {
        const body = await response.json();
        if (typeof body?.detail === "string") detail = body.detail;
      } catch {
        /* réponse sans JSON */
      }
      throw new MealApiError(detail, response.status);
    }
    return (await response.json()) as T;
  } catch (error) {
    if (error instanceof MealApiError) throw error;
    if ((error as Error)?.name === "AbortError") {
      throw new MealApiError("L'analyse a pris trop de temps. Réessayez avec une photo plus petite.");
    }
    throw new MealApiError(
      "Le service de détection de repas ne répond pas. Vérifiez qu'il est lancé sur " + MEAL_API_URL + "."
    );
  } finally {
    clearTimeout(timer);
  }
}

const json = (body: unknown): RequestInit => ({
  method: "POST",
  headers: { "Content-Type": "application/json", Accept: "application/json" },
  body: JSON.stringify(body),
});

export const mealDetectionService = {
  health: () => request<MealHealth>("/api/health", undefined, 5000),
  catalog: () => request<Catalog>("/api/catalog"),

  /** Analyse d'une photo : peut prendre jusqu'à 2 minutes sur processeur */
  analyse: (file: File) => {
    const form = new FormData();
    form.append("image", file);
    return request<Analysis>("/api/analyses", { method: "POST", body: form }, 180000);
  },

  recalculate: (jobId: string, corrections: Corrections) =>
    request<Analysis>(`/api/analyses/${jobId}/recalculate`, json(corrections), 60000),

  manual: (entries: { name: string; food_code: string | null; grams: number | null }[]) =>
    request<ManualResult>("/api/manual", json({ entries })),

  previewUrl: (analysis: Analysis) => `${MEAL_API_URL}${analysis.preview_url}`,
  markerUrl: () => `${MEAL_API_URL}/api/marker`,
};
