import { apiClient } from "@/lib/api";
import { MealLog } from "@/types";

export interface CreateMealPayload {
  date: string;
  mealType: "BREAKFAST" | "LUNCH" | "DINNER" | "SNACK";
  items: Array<{
    name: string;
    calories: number;
    protein: number;
    carbs: number;
    fat: number;
    quantityInGrams: number;
  }>;
  imageUrl?: string;
}

export interface UserTargets {
  dailyCalories: number;
  dailyProtein: number;
  dailyCarbs: number;
  dailyFat: number;
}

/* ---------------------------------------------------------------------
   Tant que le backend n'a pas d'endpoint /meals, les repas sont gardés
   dans le navigateur. Si le backend répond, c'est lui qui est utilisé.
   --------------------------------------------------------------------- */
const LOCAL_KEY = "nutrifit_meals";

function readLocal(): MealLog[] | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(LOCAL_KEY);
    return raw ? (JSON.parse(raw) as MealLog[]) : null;
  } catch {
    return null;
  }
}

function writeLocal(meals: MealLog[]) {
  window.localStorage.setItem(LOCAL_KEY, JSON.stringify(meals));
}

export const nutritionApiService = {
  // Repas d'une date (GET /api/meals?date=YYYY-MM-DD)
  getMealsByDate: async (date: string): Promise<MealLog[]> => {
    try {
      const response = await apiClient.get<MealLog[]>("/meals", { params: { date }, timeout: 3000 });
      return response.data;
    } catch {
      const local = readLocal();
      // Aucun repas enregistré pour l'instant : on montre un exemple
      if (local === null) return getDemoMeals(date);
      return local.filter((meal) => meal.date === date);
    }
  },

  // Cibles personnalisées (GET /api/users/me/targets)
  getUserTargets: async (): Promise<UserTargets> => {
    try {
      const response = await apiClient.get<UserTargets>("/users/me/targets", { timeout: 3000 });
      return response.data;
    } catch {
      return { dailyCalories: 2300, dailyProtein: 140, dailyCarbs: 250, dailyFat: 70 };
    }
  },

  // Supprimer un repas (DELETE /api/meals/{id})
  deleteMeal: async (id: string): Promise<void> => {
    try {
      await apiClient.delete(`/meals/${id}`, { timeout: 3000 });
    } catch {
      const local = readLocal() ?? [];
      writeLocal(local.filter((meal) => meal.id !== id));
    }
  },

  // Enregistrer un repas dans le journal (POST /api/meals)
  saveMeal: async (payload: CreateMealPayload): Promise<MealLog> => {
    try {
      const response = await apiClient.post<MealLog>("/meals", payload, { timeout: 3000 });
      return response.data;
    } catch {
      const meal: MealLog = {
        id: "meal-" + Date.now(),
        userId: "local",
        mealType: payload.mealType,
        date: payload.date,
        items: payload.items.map((item, index) => ({ id: `item-${Date.now()}-${index}`, ...item })),
        totalCalories: Math.round(payload.items.reduce((sum, item) => sum + item.calories, 0)),
        imageUrl: payload.imageUrl,
      };
      writeLocal([...(readLocal() ?? []), meal]);
      return meal;
    }
  },
};

// Exemple affiché tant qu'aucun repas n'a été enregistré
function getDemoMeals(date: string): MealLog[] {
  return [
    {
      id: "demo-1",
      userId: "demo",
      mealType: "BREAKFAST",
      date,
      totalCalories: 450,
      items: [
        { id: "d-1", name: "Flocons d'avoine et lait d'amande", calories: 250, protein: 12, carbs: 42, fat: 5, quantityInGrams: 80 },
        { id: "d-2", name: "Banane et myrtilles", calories: 120, protein: 2, carbs: 28, fat: 0.5, quantityInGrams: 150 },
        { id: "d-3", name: "Amandes effilées", calories: 80, protein: 3, carbs: 2, fat: 7, quantityInGrams: 15 },
      ],
    },
    {
      id: "demo-2",
      userId: "demo",
      mealType: "LUNCH",
      date,
      totalCalories: 640,
      items: [
        { id: "d-4", name: "Blanc de poulet grillé", calories: 248, protein: 46, carbs: 0, fat: 5, quantityInGrams: 150 },
        { id: "d-5", name: "Riz basmati cuit", calories: 234, protein: 5, carbs: 51, fat: 1, quantityInGrams: 180 },
        { id: "d-6", name: "Brocolis vapeur", calories: 158, protein: 3, carbs: 11, fat: 12, quantityInGrams: 110 },
      ],
    },
  ];
}
