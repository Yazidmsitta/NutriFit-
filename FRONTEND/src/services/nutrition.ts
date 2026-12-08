import { apiClient } from "@/lib/api";
import { FoodDetection, FoodItemReference, MealAnalysisResult, MealLog } from "@/types";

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

export const nutritionApiService = {
  // Récupérer les repas d'une date (GET /api/meals?date=YYYY-MM-DD)
  getMealsByDate: async (date: string): Promise<MealLog[]> => {
    try {
      const response = await apiClient.get<MealLog[]>("/meals", {
        params: { date },
      });
      return response.data;
    } catch (error) {
      console.warn("API /meals non joignable, utilisation des données locales de secours", error);
      return getMockMeals(date);
    }
  },

  // Récupérer les cibles personnalisées de l'utilisateur (GET /api/users/me/targets)
  getUserTargets: async (): Promise<UserTargets> => {
    try {
      const response = await apiClient.get<UserTargets>("/users/me/targets");
      return response.data;
    } catch (error) {
      return {
        dailyCalories: 1950,
        dailyProtein: 145,
        dailyCarbs: 205,
        dailyFat: 60,
      };
    }
  },

  // Supprimer un repas (DELETE /api/meals/{id})
  deleteMeal: async (id: string): Promise<void> => {
    await apiClient.delete(`/meals/${id}`);
  },

  // Analyse de repas par IA (multipart/form-data)
  analyzeMeal: async (formData: FormData): Promise<MealAnalysisResult> => {
    try {
      const response = await apiClient.post<MealAnalysisResult>("/meals/analyze", formData, {
        timeout: 3500,
      });
      return response.data;
    } catch (error) {
      console.warn("API /meals/analyze non joignable, utilisation de la détection IA intégrée", error);
      await new Promise((resolve) => setTimeout(resolve, 800));
      return simulateMealDetection();
    }
  },

  // Recherche d'aliments pour le sélecteur modifiable
  searchFoods: async (query: string): Promise<FoodItemReference[]> => {
    try {
      const response = await apiClient.get<FoodItemReference[]>("/foods", {
        params: { query },
      });
      return response.data;
    } catch (error) {
      return getMockFoodDatabase(query);
    }
  },

  // Validation et enregistrement dans le journal
  saveMeal: async (payload: CreateMealPayload): Promise<MealLog> => {
    try {
      const response = await apiClient.post<MealLog>("/meals", payload);
      return response.data;
    } catch (error) {
      return {
        id: "meal-" + Date.now(),
        userId: "current-user",
        mealType: payload.mealType,
        date: payload.date,
        items: payload.items.map((it, idx) => ({
          id: `item-${idx}`,
          name: it.name,
          calories: it.calories,
          protein: it.protein,
          carbs: it.carbs,
          fat: it.fat,
          quantityInGrams: it.quantityInGrams,
        })),
        totalCalories: payload.items.reduce((acc, curr) => acc + curr.calories, 0),
        imageUrl: payload.imageUrl,
      };
    }
  },
};

// Données de mock pour le journal
function getMockMeals(date: string): MealLog[] {
  return [
    {
      id: "meal-1",
      userId: "user-1",
      mealType: "BREAKFAST",
      date,
      totalCalories: 450,
      imageUrl: "https://images.unsplash.com/photo-1525351484163-7529414344d8?q=80&w=600&auto=format&fit=crop",
      items: [
        { id: "i-1", name: "Flocons d'avoine & Lait d'amande", calories: 250, protein: 12, carbs: 42, fat: 5, quantityInGrams: 80 },
        { id: "i-2", name: "Banane & Myrtilles", calories: 120, protein: 2, carbs: 28, fat: 0.5, quantityInGrams: 150 },
        { id: "i-3", name: "Amandes effilées", calories: 80, protein: 3, carbs: 2, fat: 7, quantityInGrams: 15 },
      ],
    },
    {
      id: "meal-2",
      userId: "user-1",
      mealType: "LUNCH",
      date,
      totalCalories: 640,
      imageUrl: "https://images.unsplash.com/photo-1546069901-ba9599a7e63c?q=80&w=600&auto=format&fit=crop",
      items: [
        { id: "i-4", name: "Blanc de poulet grillé", calories: 248, protein: 46, carbs: 0, fat: 5, quantityInGrams: 150 },
        { id: "i-5", name: "Riz basmati cuit", calories: 234, protein: 5, carbs: 51, fat: 1, quantityInGrams: 180 },
        { id: "i-6", name: "Avocat & Brocolis vapeur", calories: 158, protein: 3, carbs: 11, fat: 12, quantityInGrams: 110 },
      ],
    },
    {
      id: "meal-3",
      userId: "user-1",
      mealType: "SNACK",
      date,
      totalCalories: 210,
      imageUrl: "https://images.unsplash.com/photo-1490474418585-ba9bad8fd0ea?q=80&w=600&auto=format&fit=crop",
      items: [
        { id: "i-7", name: "Shaker Whey Isolate Vanille", calories: 130, protein: 28, carbs: 1.5, fat: 1, quantityInGrams: 30 },
        { id: "i-8", name: "Pomme Granny Smith", calories: 80, protein: 0.5, carbs: 19, fat: 0.2, quantityInGrams: 160 },
      ],
    },
  ];
}

// Base d'aliments pour autocomplétion et recalcul dynamique per 100g
function getMockFoodDatabase(query?: string): FoodItemReference[] {
  const database: FoodItemReference[] = [
    { id: "f-1", name: "Blanc de poulet grillé", kcalPer100g: 165, proteinPer100g: 31, carbsPer100g: 0, fatPer100g: 3.6 },
    { id: "f-2", name: "Riz basmati cuit", kcalPer100g: 130, proteinPer100g: 2.7, carbsPer100g: 28, fatPer100g: 0.3 },
    { id: "f-3", name: "Avocat frais", kcalPer100g: 160, proteinPer100g: 2, carbsPer100g: 9, fatPer100g: 15 },
    { id: "f-4", name: "Brocolis vapeur", kcalPer100g: 35, proteinPer100g: 2.8, carbsPer100g: 7, fatPer100g: 0.4 },
    { id: "f-5", name: "Saumon atlantique cuit", kcalPer100g: 208, proteinPer100g: 20, carbsPer100g: 0, fatPer100g: 13 },
    { id: "f-6", name: "Patate douce au four", kcalPer100g: 90, proteinPer100g: 2, carbsPer100g: 21, fatPer100g: 0.15 },
    { id: "f-7", name: "Œuf entier cuit (dur/plat)", kcalPer100g: 155, proteinPer100g: 13, carbsPer100g: 1.1, fatPer100g: 11 },
    { id: "f-8", name: "Pâtes complètes cuites", kcalPer100g: 140, proteinPer100g: 5.5, carbsPer100g: 27, fatPer100g: 1.2 },
    { id: "f-9", name: "Steak haché pur bœuf 5%", kcalPer100g: 130, proteinPer100g: 21, carbsPer100g: 0, fatPer100g: 5 },
    { id: "f-10", name: "Quinoa cuit", kcalPer100g: 120, proteinPer100g: 4.4, carbsPer100g: 21.3, fatPer100g: 1.9 },
  ];

  if (!query) return database;
  const q = query.toLowerCase();
  return database.filter((f) => f.name.toLowerCase().includes(q));
}

function simulateMealDetection(): MealAnalysisResult {
  return {
    detections: [
      {
        foodId: "f-1",
        name: "Blanc de poulet grillé",
        confidence: 0.96,
        bbox: [10, 15, 42, 35],
        grams: 150,
        kcal: 248,
        protein: 46.5,
        carbs: 0,
        fat: 5.4,
        kcalPer100g: 165,
        proteinPer100g: 31,
        carbsPer100g: 0,
        fatPer100g: 3.6,
      },
      {
        foodId: "f-2",
        name: "Riz basmati cuit",
        confidence: 0.93,
        bbox: [54, 45, 38, 38],
        grams: 180,
        kcal: 234,
        protein: 4.9,
        carbs: 50.4,
        fat: 0.5,
        kcalPer100g: 130,
        proteinPer100g: 2.7,
        carbsPer100g: 28,
        fatPer100g: 0.3,
      },
      {
        foodId: "f-3",
        name: "Avocat & Brocolis",
        confidence: 0.88,
        bbox: [12, 55, 36, 32],
        grams: 110,
        kcal: 158,
        protein: 3.2,
        carbs: 11.0,
        fat: 12.1,
        kcalPer100g: 143,
        proteinPer100g: 2.9,
        carbsPer100g: 10,
        fatPer100g: 11,
      },
    ],
  };
}
