import React from "react";
import { Metadata } from "next";
import GymDetailsClient from "@/components/features/gyms/gym-details-client";
import { gymsApiService } from "@/services/gyms";

interface GymPageProps {
  params: {
    id: string;
  };
}

export async function generateMetadata({ params }: GymPageProps): Promise<Metadata> {
  try {
    const gym = await gymsApiService.getGymById(params.id);
    return {
      title: `${gym.name} — Smart NutriFit`,
      description: `${gym.name} à ${gym.city}. ${gym.address}. Équipements, avis et réservation d'abonnement.`,
    };
  } catch (e) {
    return {
      title: "Salle de sport — Smart NutriFit",
    };
  }
}

export default function GymDetailsPage({ params }: GymPageProps) {
  return <GymDetailsClient gymId={params.id} />;
}

