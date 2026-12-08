import { redirect } from "next/navigation";

// Le journal alimentaire unique se trouve sur /journal
export default function NutritionJournalRedirect() {
  redirect("/journal");
}
