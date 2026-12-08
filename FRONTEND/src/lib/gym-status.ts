import { OpeningHour } from "@/types";

export interface ComputedStatus {
  isOpen: boolean;
  message: string;
}

/**
 * Calcule l'état d'ouverture ou de fermeture actuel à partir des horaires de la salle.
 */
export function computeOpenStatus(openingHours?: OpeningHour[]): ComputedStatus {
  if (!openingHours || openingHours.length === 0) {
    return { isOpen: true, message: "Ouvert aujourd'hui" };
  }

  const now = new Date();
  const dayIndex = now.getDay(); // 0 = Dimanche, 1 = Lundi, ...
  const dayMapping: Record<number, string> = {
    0: "DIMANCHE",
    1: "LUNDI",
    2: "MARDI",
    3: "MERCREDI",
    4: "JEUDI",
    5: "VENDREDI",
    6: "SAMEDI",
  };

  const currentDayCode = dayMapping[dayIndex];
  const todaySchedule = openingHours.find((h) => h.dayOfWeek === currentDayCode);

  if (!todaySchedule || todaySchedule.isClosed) {
    return { isOpen: false, message: "Fermé aujourd'hui" };
  }

  const currentMinutes = now.getHours() * 60 + now.getMinutes();

  const [openHour, openMin] = todaySchedule.openTime.split(":").map(Number);
  const [closeHour, closeMin] = todaySchedule.closeTime.split(":").map(Number);

  const startMinutes = openHour * 60 + openMin;
  const endMinutes = closeHour * 60 + closeMin;

  if (currentMinutes >= startMinutes && currentMinutes < endMinutes) {
    return {
      isOpen: true,
      message: `Ouvert · ferme à ${todaySchedule.closeTime.replace(":", "h")}`,
    };
  } else {
    return {
      isOpen: false,
      message: `Fermé · ouvre à ${todaySchedule.openTime.replace(":", "h")}`,
    };
  }
}

