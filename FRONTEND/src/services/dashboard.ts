import { apiClient } from "@/lib/api";
import type { DashboardStats, Notification } from "@/types";

// ─── Fallback mock data ───────────────────────────────────────────
const MOCK_WEEK_STATS: DashboardStats = {
  todayCalories: 1420,
  caloriesTarget: 2000,
  todayProtein: 105,
  proteinTarget: 140,
  todayCarbs: 145,
  carbsTarget: 200,
  todayFat: 48,
  fatTarget: 65,
  weekSessions: 3,
  weekSessionsTarget: 4,
  weekValidReps: 68,
  goalProgress: 72,
  avgAccuracy: 91,
  caloriesHistory: [
    { day: "Lun", consumed: 1850, target: 2000 },
    { day: "Mar", consumed: 1720, target: 2000 },
    { day: "Mer", consumed: 2100, target: 2000 },
    { day: "Jeu", consumed: 1680, target: 2000 },
    { day: "Ven", consumed: 1920, target: 2000 },
    { day: "Sam", consumed: 2200, target: 2000 },
    { day: "Dim", consumed: 1420, target: 2000 },
  ],
  macrosBreakdown: [
    { name: "Protéines", value: 105, color: "#16A34A" },
    { name: "Glucides", value: 145, color: "#0B5ED7" },
    { name: "Lipides", value: 48, color: "#6D28D9" },
  ],
  sessionsPerWeek: [
    { week: "S-4", sessions: 2 },
    { week: "S-3", sessions: 4 },
    { week: "S-2", sessions: 3 },
    { week: "S-1", sessions: 5 },
    { week: "Actuelle", sessions: 3 },
  ],
  exerciseProgress: [
    { name: "Squats", accuracy: 88, reps: 25 },
    { name: "Pompes", accuracy: 92, reps: 20 },
    { name: "Planche", accuracy: 95, reps: 0 },
    { name: "Fentes", accuracy: 85, reps: 16 },
  ],
  recentMeals: [
    { id: "m1", type: "Déjeuner", date: "Aujourd'hui 12:30", calories: 680, items: ["Poulet grillé", "Riz basmati", "Salade verte"] },
    { id: "m2", type: "Petit-déjeuner", date: "Aujourd'hui 08:15", calories: 420, items: ["Flocons d'avoine", "Banane", "Lait d'amande"] },
    { id: "m3", type: "Dîner", date: "Hier 19:45", calories: 550, items: ["Saumon", "Quinoa", "Brocoli"] },
  ],
  recentSessions: [
    { id: "sess-1", exerciseName: "Squats", date: "Aujourd'hui", accuracyScore: 88, totalReps: 25, duration: 252 },
    { id: "sess-2", exerciseName: "Pompes", date: "Hier", accuracyScore: 92, totalReps: 20, duration: 180 },
    { id: "sess-3", exerciseName: "Planche", date: "Il y a 2 jours", accuracyScore: 95, totalReps: 0, duration: 60 },
  ],
};

const MOCK_MONTH_STATS: DashboardStats = {
  ...MOCK_WEEK_STATS,
  weekSessions: 14,
  weekSessionsTarget: 16,
  weekValidReps: 280,
  goalProgress: 78,
  avgAccuracy: 89,
  caloriesHistory: [
    { day: "S1", consumed: 1800, target: 2000 },
    { day: "S2", consumed: 1900, target: 2000 },
    { day: "S3", consumed: 1750, target: 2000 },
    { day: "S4", consumed: 2050, target: 2000 },
  ],
  sessionsPerWeek: [
    { week: "S1", sessions: 3 },
    { week: "S2", sessions: 4 },
    { week: "S3", sessions: 3 },
    { week: "S4", sessions: 4 },
  ],
};

const MOCK_NOTIFICATIONS: Notification[] = [
  { id: "n1", type: "achievement", title: "Nouveau record !", message: "Vous avez atteint 30 squats valides en une séance.", read: false, createdAt: "2026-11-14T10:30:00Z" },
  { id: "n2", type: "info", title: "Objectif quotidien", message: "Il vous reste 580 kcal à consommer aujourd'hui.", read: false, createdAt: "2026-11-14T08:00:00Z" },
  { id: "n3", type: "success", title: "Séance terminée", message: "Votre séance de pompes a été enregistrée avec 92% de réussite.", read: true, createdAt: "2026-11-13T15:30:00Z" },
  { id: "n4", type: "warning", title: "Rappel", message: "Vous n'avez pas enregistré de repas depuis hier soir.", read: true, createdAt: "2026-11-13T12:00:00Z" },
];

// ─── API Service ──────────────────────────────────────────────────
export const dashboardApiService = {
  /** GET /api/stats/me?period=week|month */
  getStats: async (period: "week" | "month" = "week"): Promise<DashboardStats> => {
    try {
      const response = await apiClient.get<DashboardStats>("/stats/me", {
        params: { period },
      });
      return response.data;
    } catch {
      return period === "month" ? MOCK_MONTH_STATS : MOCK_WEEK_STATS;
    }
  },

  /** GET /api/notifications */
  getNotifications: async (): Promise<Notification[]> => {
    try {
      const response = await apiClient.get<Notification[]>("/notifications");
      return response.data;
    } catch {
      return MOCK_NOTIFICATIONS;
    }
  },

  /** PUT /api/notifications/:id/read */
  markNotificationRead: async (id: string): Promise<void> => {
    try {
      await apiClient.put(`/notifications/${id}/read`);
    } catch {
      // Silently fail for fallback
    }
  },

  /** PUT /api/notifications/read-all */
  markAllNotificationsRead: async (): Promise<void> => {
    try {
      await apiClient.put("/notifications/read-all");
    } catch {
      // Silently fail for fallback
    }
  },
};

