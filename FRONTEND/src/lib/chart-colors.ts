"use client";

import { useEffect, useState } from "react";
import { useTheme } from "next-themes";

/**
 * Palette des graphiques (Recharts, anneaux SVG), alignée sur la charte Énergie.
 * Les attributs SVG n'acceptent pas toujours les variables CSS : on fournit donc
 * des couleurs concrètes, différentes en mode clair et en mode sombre.
 */
export interface ChartColors {
  lime: string; // série principale (protéines, consommé…)
  ink: string; // série secondaire (glucides, séances…) : encre en clair, presque blanc en sombre
  slate: string; // série tertiaire (lipides)
  amber: string; // calories
  danger: string; // objectif / limite
  axis: string; // libellés des axes
}

const LIGHT: ChartColors = {
  lime: "#9CCB12",
  ink: "#0E1116",
  slate: "#8A919E",
  amber: "#F59E0B",
  danger: "#EF4444",
  axis: "#5B6270",
};

const DARK: ChartColors = {
  lime: "#C6F432",
  ink: "#E6E9EE",
  slate: "#7C8594",
  amber: "#FBBF24",
  danger: "#F87171",
  axis: "#9AA3B0",
};

export function useChartColors(): ChartColors {
  const { resolvedTheme } = useTheme();
  // Le serveur ne connaît pas le thème : on rend d'abord la palette claire (comme lui),
  // puis on bascule une fois monté, sinon React garderait les couleurs du serveur.
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);
  return mounted && resolvedTheme === "dark" ? DARK : LIGHT;
}

/** Couleur par macronutriment, dans l'ordre d'affichage habituel */
export function macroColor(colors: ChartColors, name: string): string {
  const key = name.toLowerCase();
  if (key.startsWith("prot")) return colors.lime;
  if (key.startsWith("gluc") || key.startsWith("carb")) return colors.ink;
  if (key.startsWith("lip") || key.startsWith("fat")) return colors.slate;
  return colors.amber;
}

/** Style commun des infobulles Recharts */
export const tooltipStyle = {
  backgroundColor: "hsl(var(--card))",
  borderColor: "hsl(var(--border))",
  color: "hsl(var(--foreground))",
  borderRadius: "0.75rem",
  fontSize: "0.8rem",
};
