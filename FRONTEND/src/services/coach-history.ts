/**
 * Historique des séances du coach virtuel, gardé dans le navigateur (localStorage)
 * tant que le backend n'a pas d'endpoint pour les séances.
 */

export interface CoachSessionRecord {
  id: string;
  date: string; // ISO
  durationSeconds: number;
  totalReps: number;
  sets: number;
  targetReps: number;
  mode: "auto" | "manual";
  exercises: Record<string, number>; // id exercice -> répétitions
  postureScore: number | null; // % d'images avec posture correcte
}

const KEY = "nutrifit_coach_sessions";

export function loadCoachSessions(): CoachSessionRecord[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = window.localStorage.getItem(KEY);
    return raw ? (JSON.parse(raw) as CoachSessionRecord[]) : [];
  } catch {
    return [];
  }
}

export function saveCoachSession(record: CoachSessionRecord): void {
  const all = [record, ...loadCoachSessions()].slice(0, 100);
  window.localStorage.setItem(KEY, JSON.stringify(all));
}

export function deleteCoachSession(id: string): void {
  const all = loadCoachSessions().filter((s) => s.id !== id);
  window.localStorage.setItem(KEY, JSON.stringify(all));
}
