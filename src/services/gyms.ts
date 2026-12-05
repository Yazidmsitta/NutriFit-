import { apiClient } from "@/lib/api";
import { Gym, GymReview } from "@/types";

export interface GymFilters {
  city?: string;
  minPrice?: number;
  maxPrice?: number;
  equipment?: string;
  minRating?: number;
  openNow?: boolean;
  sort?: "price_asc" | "price_desc" | "rating_desc" | "distance_asc";
  lat?: number;
  lng?: number;
}

export interface CreateReviewPayload {
  rating: number;
  comment: string;
}

export const gymsApiService = {
  getGyms: async (filters: GymFilters): Promise<Gym[]> => {
    const params: Record<string, any> = {};

    if (filters.city) params.city = filters.city;
    if (filters.minPrice !== undefined) params.minPrice = filters.minPrice;
    if (filters.maxPrice !== undefined) params.maxPrice = filters.maxPrice;
    if (filters.equipment) params.equipment = filters.equipment;
    if (filters.minRating !== undefined) params.minRating = filters.minRating;
    if (filters.openNow !== undefined) params.openNow = filters.openNow;
    if (filters.sort) params.sort = filters.sort;
    if (filters.lat !== undefined && filters.lng !== undefined) {
      params.lat = filters.lat;
      params.lng = filters.lng;
    }

    try {
      const response = await apiClient.get<Gym[]>("/gyms", { params });
      return response.data;
    } catch (error) {
      return getMockGyms(filters);
    }
  },

  getGymById: async (id: string): Promise<Gym> => {
    try {
      const response = await apiClient.get<Gym>(`/gyms/${id}`);
      return response.data;
    } catch (error) {
      const found = getMockGyms({}).find((g) => g.id === id);
      if (found) return found;
      // Retourne une salle par défaut si introuvable
      return getMockGyms({})[0];
    }
  },

  getGymReviews: async (gymId: string): Promise<GymReview[]> => {
    try {
      const response = await apiClient.get<GymReview[]>(`/gyms/${gymId}/reviews`);
      return response.data;
    } catch (error) {
      return getMockReviews(gymId);
    }
  },

  createReview: async (gymId: string, payload: CreateReviewPayload): Promise<GymReview> => {
    const response = await apiClient.post<GymReview>(`/gyms/${gymId}/reviews`, payload);
    return response.data;
  },

  deleteGym: async (gymId: string): Promise<void> => {
    await apiClient.delete(`/gyms/${gymId}`);
  },
};

// Données de mock complètes pour les détails
function getMockGyms(filters: GymFilters): Gym[] {
  const defaultHours = [
    { dayOfWeek: "LUNDI" as const, dayLabel: "Lundi", openTime: "06:30", closeTime: "22:00" },
    { dayOfWeek: "MARDI" as const, dayLabel: "Mardi", openTime: "06:30", closeTime: "22:00" },
    { dayOfWeek: "MERCREDI" as const, dayLabel: "Mercredi", openTime: "06:30", closeTime: "22:00" },
    { dayOfWeek: "JEUDI" as const, dayLabel: "Jeudi", openTime: "06:30", closeTime: "22:00" },
    { dayOfWeek: "VENDREDI" as const, dayLabel: "Vendredi", openTime: "06:30", closeTime: "22:00" },
    { dayOfWeek: "SAMEDI" as const, dayLabel: "Samedi", openTime: "08:00", closeTime: "20:00" },
    { dayOfWeek: "DIMANCHE" as const, dayLabel: "Dimanche", openTime: "09:00", closeTime: "18:00" },
  ];

  return [
    {
      id: "gym-1",
      name: "Fitness Park République",
      address: "24 Place de la République",
      city: "Paris",
      latitude: 48.8675,
      longitude: 2.3638,
      rating: 4.8,
      reviewCount: 342,
      pricingPerMonth: 30,
      amenities: ["Musculation", "Cardio", "Piscine", "Sauna", "CrossFit", "Hammam"],
      imageUrl: "https://images.unsplash.com/photo-1534438327276-14e5300c3a48?q=80&w=1200&auto=format&fit=crop",
      galleryImages: [
        "https://images.unsplash.com/photo-1534438327276-14e5300c3a48?q=80&w=600&auto=format&fit=crop",
        "https://images.unsplash.com/photo-1540497077202-7c8a3999166f?q=80&w=600&auto=format&fit=crop",
        "https://images.unsplash.com/photo-1517838277536-f5f99be501cd?q=80&w=600&auto=format&fit=crop",
        "https://images.unsplash.com/photo-1571902943202-507ec2618e8f?q=80&w=600&auto=format&fit=crop",
      ],
      openingHours: defaultHours,
    },
    {
      id: "gym-2",
      name: "Neoness Bastille",
      address: "18 Boulevard Richard Lenoir",
      city: "Paris",
      latitude: 48.8556,
      longitude: 2.3708,
      rating: 4.5,
      reviewCount: 215,
      pricingPerMonth: 25,
      amenities: ["Cardio", "Musculation", "Cours collectifs", "Climatisation"],
      imageUrl: "https://images.unsplash.com/photo-1540497077202-7c8a3999166f?q=80&w=1200&auto=format&fit=crop",
      galleryImages: [
        "https://images.unsplash.com/photo-1540497077202-7c8a3999166f?q=80&w=600&auto=format&fit=crop",
        "https://images.unsplash.com/photo-1534438327276-14e5300c3a48?q=80&w=600&auto=format&fit=crop",
      ],
      openingHours: defaultHours,
    },
    {
      id: "gym-3",
      name: "Atlas Fitness Club",
      address: "142 Boulevard Zerktouni",
      city: "Casablanca",
      latitude: 33.5898,
      longitude: -7.6322,
      rating: 4.8,
      reviewCount: 124,
      pricingPerMonth: 35,
      amenities: ["Musculation", "Cardio", "Piscine", "Cours collectifs", "Sauna"],
      imageUrl: "https://images.unsplash.com/photo-1517838277536-f5f99be501cd?q=80&w=1200&auto=format&fit=crop",
      galleryImages: [
        "https://images.unsplash.com/photo-1517838277536-f5f99be501cd?q=80&w=600&auto=format&fit=crop",
        "https://images.unsplash.com/photo-1574680096145-d05b474e2155?q=80&w=600&auto=format&fit=crop",
      ],
      openingHours: defaultHours,
    },
  ];
}

function getMockReviews(gymId: string): GymReview[] {
  return [
    {
      id: "rev-1",
      gymId,
      userId: "usr-1",
      userName: "Thomas V.",
      rating: 5,
      comment: "Matériel haut de gamme Technogym et Hammer Strength. Les coachs sont disponibles et les vestiaires impeccables.",
      createdAt: "Il y a 2 jours",
    },
    {
      id: "rev-2",
      gymId,
      userId: "usr-2",
      userName: "Sarah L.",
      rating: 5,
      comment: "Super ambiance, la piscine et l'espace sauna après les séances de HIIT sont un vrai régal !",
      createdAt: "Il y a 1 semaine",
    },
    {
      id: "rev-3",
      gymId,
      userId: "usr-3",
      userName: "Marc Antoine",
      rating: 4,
      comment: "Très bonne salle, un peu de monde aux heures de pointe (18h-20h) mais les machines sont doublées.",
      createdAt: "Il y a 2 semaines",
    },
    {
      id: "rev-4",
      gymId,
      userId: "usr-4",
      userName: "Élodie D.",
      rating: 5,
      comment: "Abonnement très vite rentabilisé. Propre, spacieux et cours collectifs au top.",
      createdAt: "Il y a 3 semaines",
    },
  ];
}
