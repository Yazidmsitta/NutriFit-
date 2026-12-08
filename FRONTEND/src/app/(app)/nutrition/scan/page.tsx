import { redirect } from "next/navigation";

// Ancienne adresse : l'analyse de repas se trouve sur /nutrition/analyze
export default function NutritionScanRedirect() {
  redirect("/nutrition/analyze");
}
