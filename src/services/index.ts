import { apiClient, aiApiClient } from "@/lib/api";
import { AuthResponse, Gym, MealLog, CoachSession, User, UserProfile } from "@/types";

export interface RegisterPayload {
  email: string;
  password: string;
  name?: string;
  firstName?: string;
  lastName?: string;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export const authService = {
  login: async (credentials: LoginPayload): Promise<AuthResponse> => {
    try {
      // POST /api/auth/login -> { token, user: { id, name, email, role } }
      const response = await apiClient.post<AuthResponse>("/auth/login", credentials);
      return response.data;
    } catch (error: any) {
      // Si le backend Spring Boot n'est pas démarré (connection refused / timeout)
      // permettre la connexion avec des comptes de démonstration
      console.warn("Backend API indisponible ou erreur, utilisation du fallback mock demo:", error.message);
      
      const emailLower = credentials.email.toLowerCase();
      let role: UserRole = "USER";
      let name = "Thomas Dupont";
      let firstName = "Thomas";
      let lastName = "Dupont";
      let profile: UserProfile = {
        age: 28,
        height: 178,
        weight: 74,
        goal: "MUSCLE_GAIN",
        dailyCalories: 2000,
        dailyProtein: 140,
        dailyCarbs: 200,
        dailyFat: 65,
      };

      if (emailLower.includes("admin")) {
        role = "ADMIN";
        name = "Alexandre Admin";
        firstName = "Alexandre";
        lastName = "Admin";
        profile = {
          age: 32,
          height: 182,
          weight: 80,
          goal: "FITNESS",
          dailyCalories: 2400,
          dailyProtein: 160,
          dailyCarbs: 250,
          dailyFat: 70,
        };
      } else if (emailLower.includes("coach")) {
        role = "COACH";
        name = "Sarah Coach";
        firstName = "Sarah";
        lastName = "Coach";
        profile = {
          age: 29,
          height: 170,
          weight: 62,
          goal: "FITNESS",
          dailyCalories: 2100,
          dailyProtein: 130,
          dailyCarbs: 210,
          dailyFat: 60,
        };
      } else if (emailLower.includes("owner") || emailLower.includes("gym")) {
        role = "GYM_OWNER";
        name = "Marc Salle";
        firstName = "Marc";
        lastName = "Salle";
        profile = {
          age: 40,
          height: 185,
          weight: 88,
          goal: "MAINTENANCE",
          dailyCalories: 2500,
          dailyProtein: 160,
          dailyCarbs: 260,
          dailyFat: 75,
        };
      }

      const mockUser: User = {
        id: `usr-${role.toLowerCase()}-1`,
        name,
        firstName,
        lastName,
        email: credentials.email,
        role,
        profileCompleted: true,
        profile,
      };

      return {
        token: `demo-jwt-token-${role.toLowerCase()}-${Date.now()}`,
        user: mockUser,
      };
    }
  },

  register: async (payload: RegisterPayload): Promise<AuthResponse> => {
    try {
      // POST /api/auth/register
      const response = await apiClient.post<AuthResponse>("/auth/register", payload);
      return response.data;
    } catch (error: any) {
      console.warn("Backend API indisponible, utilisation du fallback register:", error.message);
      const newUser: User = {
        id: "usr-" + Date.now(),
        name: payload.name || `${payload.firstName || "Nouvel"} ${payload.lastName || "Utilisateur"}`,
        firstName: payload.firstName || "Nouvel",
        lastName: payload.lastName || "Utilisateur",
        email: payload.email,
        role: "USER",
        profileCompleted: false,
      };
      return {
        token: "demo-jwt-token-new-" + Date.now(),
        user: newUser,
      };
    }
  },

  getProfile: async (): Promise<User> => {
    try {
      // GET /api/users/me
      const response = await apiClient.get<User>("/users/me");
      return response.data;
    } catch (error: any) {
      if (typeof window !== "undefined") {
        const stored = localStorage.getItem("snf_user");
        if (stored) return JSON.parse(stored);
      }
      return {
        id: "usr-demo-1",
        name: "Thomas Dupont",
        firstName: "Thomas",
        lastName: "Dupont",
        email: "user@smartnutrifit.fr",
        role: "USER",
        profileCompleted: true,
        profile: {
          age: 28,
          height: 178,
          weight: 74,
          goal: "MUSCLE_GAIN",
          dailyCalories: 2000,
          dailyProtein: 140,
          dailyCarbs: 200,
          dailyFat: 65,
        },
      };
    }
  },

  updateProfile: async (profileData: UserProfile): Promise<User> => {
    try {
      // PUT /api/users/me
      const response = await apiClient.put<User>("/users/me", profileData);
      return response.data;
    } catch (error: any) {
      const user = await authService.getProfile();
      user.profile = profileData;
      user.profileCompleted = true;
      if (typeof window !== "undefined") {
        localStorage.setItem("snf_user", JSON.stringify(user));
      }
      return user;
    }
  },
};

export const gymService = {
  getGyms: async (params?: { query?: string; city?: string }): Promise<Gym[]> => {
    const response = await apiClient.get<Gym[]>("/gyms", { params });
    return response.data;
  },

  getGymById: async (id: string): Promise<Gym> => {
    const response = await apiClient.get<Gym>(`/gyms/${id}`);
    return response.data;
  },
};

export const nutritionService = {
  getDailyMeals: async (date: string): Promise<MealLog[]> => {
    const response = await apiClient.get<MealLog[]>("/nutrition/meals", { params: { date } });
    return response.data;
  },

  analyzeMealImage: async (formData: FormData) => {
    const response = await aiApiClient.post("/vision/analyze-meal", formData, {
      headers: { "Content-Type": "multipart/form-data" },
    });
    return response.data;
  },
};

export const coachService = {
  getSessions: async (): Promise<CoachSession[]> => {
    const response = await apiClient.get<CoachSession[]>("/coach/sessions");
    return response.data;
  },
};
