/**
 * Common and domain types for Smart NutriFit
 */

export type UserRole = "USER" | "COACH" | "GYM_OWNER" | "ADMIN";

export type FitnessGoal =
  | "WEIGHT_LOSS"
  | "MUSCLE_GAIN"
  | "MAINTENANCE"
  | "FITNESS";

export interface UserProfile {
  age?: number;
  height?: number; // cm
  weight?: number; // kg
  goal?: FitnessGoal;
  activityLevel?: "SEDENTARY" | "MODERATE" | "ACTIVE" | "VERY_ACTIVE";
  dailyCalories?: number;
  dailyProtein?: number;
  dailyCarbs?: number;
  dailyFat?: number;
}

export interface User {
  id: string;
  name?: string;
  firstName?: string;
  lastName?: string;
  email: string;
  role: UserRole;
  avatarUrl?: string;
  profileCompleted?: boolean;
  profile?: UserProfile;
}

export interface AuthResponse {
  token?: string;
  accessToken?: string;
  refreshToken?: string;
  user: User;
}

export interface OpeningHour {
  dayOfWeek: "LUNDI" | "MARDI" | "MERCREDI" | "JEUDI" | "VENDREDI" | "SAMEDI" | "DIMANCHE";
  dayLabel: string;
  openTime: string; // "06:30"
  closeTime: string; // "22:00"
  isClosed?: boolean;
}

export interface GymReview {
  id: string;
  gymId: string;
  userId: string;
  userName: string;
  userAvatar?: string;
  rating: number; // 1 to 5
  comment: string;
  createdAt: string;
}

export interface Gym {
  id: string;
  name: string;
  address: string;
  city: string;
  latitude: number;
  longitude: number;
  rating: number;
  reviewCount: number;
  imageUrl?: string;
  galleryImages?: string[];
  amenities: string[];
  pricingPerMonth: number;
  openingHours?: OpeningHour[];
}

export interface FoodItemReference {
  id: string;
  name: string;
  category?: string;
  kcalPer100g: number;
  proteinPer100g: number;
  carbsPer100g: number;
  fatPer100g: number;
}

export interface FoodDetection {
  foodId: string;
  name: string;
  confidence: number; // 0 à 1 (ex: 0.96 = 96%)
  bbox: [number, number, number, number]; // [x, y, w, h] en pourcentage 0-100 ou pixels
  grams: number;
  kcal: number;
  protein: number;
  carbs: number;
  fat: number;
  // valeurs de référence par 100g pour recalcul dynamique
  kcalPer100g?: number;
  proteinPer100g?: number;
  carbsPer100g?: number;
  fatPer100g?: number;
}

export interface MealAnalysisResult {
  imageUrl?: string;
  detections: FoodDetection[];
}

export interface FoodItem {
  id: string;
  name: string;
  calories: number;
  protein: number;
  carbs: number;
  fat: number;
  quantityInGrams: number;
}

export interface MealLog {
  id: string;
  userId: string;
  mealType: "BREAKFAST" | "LUNCH" | "DINNER" | "SNACK";
  date: string;
  items: FoodItem[];
  totalCalories: number;
  imageUrl?: string;
}

export interface CoachSession {
  id: string;
  coachId: string;
  coachName: string;
  exerciseType: string;
  durationSeconds: number;
  repsCount: number;
  accuracyScore: number;
  date: string;
}

export interface ApiResponse<T> {
  data: T;
  message?: string;
  success: boolean;
}

// ─── Coach Session Types ──────────────────────────────────────────
export interface SessionError {
  type: string;
  count: number;
  message: string;
  tip?: string;
}

export interface RepDataPoint {
  rep: number;
  quality: number;
  kneeAngle?: number;
  hipAngle?: number;
  elbowAngle?: number;
  hadError: boolean;
}

export interface SessionSummaryDetailed {
  id: string;
  exerciseId: string;
  exerciseName: string;
  exerciseCategory: string;
  duration: number;
  totalReps: number;
  validReps: number;
  accuracyScore: number;
  errors: SessionError[];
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

export interface PaginatedResponse<T> {
  content: T[];
  totalPages: number;
  totalElements: number;
  currentPage: number;
  size: number;
}

// ─── Dashboard Types ──────────────────────────────────────────────
export interface DashboardStats {
  todayCalories: number;
  caloriesTarget: number;
  todayProtein: number;
  proteinTarget: number;
  todayCarbs: number;
  carbsTarget: number;
  todayFat: number;
  fatTarget: number;
  weekSessions: number;
  weekSessionsTarget: number;
  weekValidReps: number;
  goalProgress: number;
  avgAccuracy: number;
  caloriesHistory: Array<{ day: string; consumed: number; target: number }>;
  macrosBreakdown: Array<{ name: string; value: number; color: string }>;
  sessionsPerWeek: Array<{ week: string; sessions: number }>;
  exerciseProgress: Array<{ name: string; accuracy: number; reps: number }>;
  recentMeals: Array<{
    id: string;
    type: string;
    date: string;
    calories: number;
    items: string[];
  }>;
  recentSessions: Array<{
    id: string;
    exerciseName: string;
    date: string;
    accuracyScore: number;
    totalReps: number;
    duration: number;
  }>;
}

export interface Notification {
  id: string;
  type: "info" | "success" | "warning" | "achievement";
  title: string;
  message: string;
  read: boolean;
  createdAt: string;
}
