"use client";

import React, { useState } from "react";
import { useChartColors } from "@/lib/chart-colors";
import Link from "next/link";
import Image from "next/image";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  ChevronLeft,
  ChevronRight,
  Camera,
  Trash2,
  Calendar,
  Utensils,
  Plus,
  Flame,
  AlertCircle,
  Clock,
  Sparkles,
} from "lucide-react";

import { PageHeader } from "@/components/ui/page-header";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { MacroRing } from "@/components/ui/macro-ring";
import { ProgressBar } from "@/components/ui/progress-bar";
import { EmptyState } from "@/components/ui/empty-state";
import { Skeleton } from "@/components/ui/skeleton";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import { nutritionApiService, UserTargets } from "@/services/nutrition";
import { MealLog } from "@/types";
import { useToast } from "@/components/ui/toast";
import { cn } from "@/lib/utils";

// Formatage de la date en ISO (YYYY-MM-DD) et pour l'affichage en français
function formatDateIso(date: Date): string {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function formatDateFriendly(date: Date): string {
  const today = new Date();
  today.setHours(0, 0, 0, 0);

  const target = new Date(date);
  target.setHours(0, 0, 0, 0);

  const diffTime = target.getTime() - today.getTime();
  const diffDays = Math.round(diffTime / (1000 * 60 * 60 * 24));

  if (diffDays === 0) return "Aujourd'hui";
  if (diffDays === -1) return "Hier";
  if (diffDays === 1) return "Demain";

  return target.toLocaleDateString("fr-FR", {
    weekday: "short",
    day: "numeric",
    month: "short",
  });
}

const mealTypeLabels: Record<string, { label: string; time: string; color: string }> = {
  BREAKFAST: { label: "Petit-déjeuner", time: "08h00", color: "text-amber-500 bg-amber-500/10 border-amber-500/20" },
  LUNCH: { label: "Déjeuner", time: "12h45", color: "text-nutrition bg-nutrition/10 border-nutrition/20" },
  SNACK: { label: "Collation", time: "16h30", color: "text-ink-600 bg-ink-600/10 border-ink-600/20 dark:text-ink-300 dark:bg-ink-300/10 dark:border-ink-300/20" },
  DINNER: { label: "Dîner", time: "19h45", color: "text-gym bg-gym/10 border-gym/20" },
};

export default function JournalPage() {
  const chart = useChartColors();
  const queryClient = useQueryClient();
  const { showToast } = useToast();

  const [currentDate, setCurrentDate] = useState<Date>(new Date());
  const dateIso = formatDateIso(currentDate);

  const [mealToDelete, setMealToDelete] = useState<MealLog | null>(null);

  // 1. Navigation date (précédent / suivant)
  const handlePrevDay = () => {
    setCurrentDate((prev) => {
      const d = new Date(prev);
      d.setDate(d.getDate() - 1);
      return d;
    });
  };

  const handleNextDay = () => {
    setCurrentDate((prev) => {
      const d = new Date(prev);
      d.setDate(d.getDate() + 1);
      return d;
    });
  };

  // 2. Requête Cibles de l'utilisateur (GET /api/users/me/targets)
  const { data: targets = { dailyCalories: 1950, dailyProtein: 145, dailyCarbs: 205, dailyFat: 60 } } =
    useQuery<UserTargets>({
      queryKey: ["user-targets"],
      queryFn: nutritionApiService.getUserTargets,
      staleTime: 5 * 60 * 1000,
    });

  // 3. Requête Repas du jour (GET /api/meals?date=YYYY-MM-DD)
  const {
    data: meals = [],
    isLoading: isLoadingMeals,
    isError: isErrorMeals,
  } = useQuery<MealLog[]>({
    queryKey: ["meals", dateIso],
    queryFn: () => nutritionApiService.getMealsByDate(dateIso),
    staleTime: 30 * 1000,
  });

  // 4. Mutation de suppression avec mise à jour optimiste (DELETE /api/meals/{id})
  const deleteMutation = useMutation({
    mutationFn: (mealId: string) => nutritionApiService.deleteMeal(mealId),
    onMutate: async (mealId) => {
      await queryClient.cancelQueries({ queryKey: ["meals", dateIso] });
      const previousMeals = queryClient.getQueryData<MealLog[]>(["meals", dateIso]);

      queryClient.setQueryData<MealLog[]>(["meals", dateIso], (old = []) =>
        old.filter((m) => m.id !== mealId)
      );

      return { previousMeals };
    },
    onError: (_err, _mealId, context) => {
      if (context?.previousMeals) {
        queryClient.setQueryData(["meals", dateIso], context.previousMeals);
      }
      showToast({
        type: "error",
        title: "Échec de suppression",
        description: "Une erreur est survenue lors de la suppression du repas.",
      });
    },
    onSuccess: () => {
      showToast({
        type: "success",
        title: "Repas supprimé",
        description: "Le repas a bien été retiré de votre journal.",
      });
    },
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: ["meals", dateIso] });
    },
  });

  // Calculs totaux de la journée
  const totalCalories = meals.reduce((acc, m) => acc + m.totalCalories, 0);
  const totalProtein = Math.round(
    meals.reduce((acc, m) => acc + m.items.reduce((sum, it) => sum + it.protein, 0), 0)
  );
  const totalCarbs = Math.round(
    meals.reduce((acc, m) => acc + m.items.reduce((sum, it) => sum + it.carbs, 0), 0)
  );
  const totalFat = Math.round(
    meals.reduce((acc, m) => acc + m.items.reduce((sum, it) => sum + it.fat, 0), 0)
  );

  const remainingCalories = targets.dailyCalories - totalCalories;

  // Tri des repas par type (BREAKFAST -> LUNCH -> SNACK -> DINNER)
  const mealOrder = ["BREAKFAST", "LUNCH", "SNACK", "DINNER"];
  const sortedMeals = [...meals].sort(
    (a, b) => mealOrder.indexOf(a.mealType) - mealOrder.indexOf(b.mealType)
  );

  return (
    <div className="space-y-8 animate-in fade-in-50 duration-300 pb-28">
      {/* Header & Date Navigation */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-border/40 pb-5">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-foreground tracking-tight">
            Journal alimentaire
          </h1>
          <p className="text-xs sm:text-sm text-muted-foreground mt-0.5">
            Suivi quotidien des macronutriments et historique de vos assiettes analysées.
          </p>
        </div>

        {/* Date Selector Switcher */}
        <div className="flex items-center gap-1.5 self-start sm:self-auto rounded-xl border border-border bg-card p-1 shadow-sm">
          <Button
            variant="ghost"
            size="icon"
            onClick={handlePrevDay}
            className="h-8 w-8 rounded-lg"
            aria-label="Jour précédent"
            data-testid="journal-prev-day-button"
          >
            <ChevronLeft className="h-4 w-4" />
          </Button>

          <span
            className="px-3 text-xs sm:text-sm font-bold text-foreground capitalize tabular-nums min-w-[130px] text-center"
            data-testid="journal-current-date-label"
          >
            {formatDateFriendly(currentDate)} · {currentDate.getDate()}{" "}
            {currentDate.toLocaleDateString("fr-FR", { month: "short" })}
          </span>

          <Button
            variant="ghost"
            size="icon"
            onClick={handleNextDay}
            className="h-8 w-8 rounded-lg"
            aria-label="Jour suivant"
            data-testid="journal-next-day-button"
          >
            <ChevronRight className="h-4 w-4" />
          </Button>
        </div>
      </div>

      {/* ======================================================== */}
      {/* 1. DAILY SUMMARY CARD (Calories vs Goal + 3 Macro Bars)   */}
      {/* ======================================================== */}
      <Card className="rounded-2xl border border-border bg-card shadow-sm overflow-hidden">
        <CardContent className="p-6">
          <div className="grid grid-cols-1 md:grid-cols-12 gap-8 items-center">
            {/* Left: Calories Ring & Remaining */}
            <div className="md:col-span-5 flex flex-col items-center justify-center text-center border-b md:border-b-0 md:border-r border-border/60 pb-6 md:pb-0 md:pr-8">
              <MacroRing
                label="Calories consommées"
                current={totalCalories}
                target={targets.dailyCalories}
                unit="kcal"
                color={totalCalories > targets.dailyCalories ? chart.danger : chart.lime}
                size={140}
                strokeWidth={12}
              />
              <div className="mt-3">
                <span className="text-xs font-semibold text-muted-foreground block">
                  {remainingCalories >= 0
                    ? `${remainingCalories} kcal restantes pour aujourd'hui`
                    : `+${Math.abs(remainingCalories)} kcal au-dessus de l'objectif`}
                </span>
              </div>
            </div>

            {/* Right: 3 Macronutrient Progress Bars */}
            <div className="md:col-span-7 space-y-4">
              <h2 className="text-xs font-bold uppercase tracking-wider text-muted-foreground">
                Répartition des macronutriments
              </h2>

              {/* Protéines Bar */}
              <div className="space-y-1.5">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-semibold text-foreground flex items-center gap-1.5">
                    <span className="h-2 w-2 rounded-full bg-nutrition" />
                    <span>Protéines</span>
                  </span>
                  <span className="font-bold tabular-nums">
                    {totalProtein} / {targets.dailyProtein} g
                  </span>
                </div>
                <ProgressBar
                  value={totalProtein}
                  max={targets.dailyProtein}
                  size="md"
                  variant="nutrition"
                  showValue={false}
                />
              </div>

              {/* Glucides Bar */}
              <div className="space-y-1.5">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-semibold text-foreground flex items-center gap-1.5">
                    <span className="h-2 w-2 rounded-full bg-gym" />
                    <span>Glucides</span>
                  </span>
                  <span className="font-bold tabular-nums">
                    {totalCarbs} / {targets.dailyCarbs} g
                  </span>
                </div>
                <ProgressBar
                  value={totalCarbs}
                  max={targets.dailyCarbs}
                  size="md"
                  variant="gym"
                  showValue={false}
                />
              </div>

              {/* Lipides Bar */}
              <div className="space-y-1.5">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-semibold text-foreground flex items-center gap-1.5">
                    <span className="h-2 w-2 rounded-full bg-coach" />
                    <span>Lipides</span>
                  </span>
                  <span className="font-bold tabular-nums">
                    {totalFat} / {targets.dailyFat} g
                  </span>
                </div>
                <ProgressBar
                  value={totalFat}
                  max={targets.dailyFat}
                  size="md"
                  variant="coach"
                  showValue={false}
                />
              </div>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* ======================================================== */}
      {/* 2. MEALS LIST (Grouped by type with edit/delete)         */}
      {/* ======================================================== */}
      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-bold text-foreground flex items-center gap-2">
            <Utensils className="h-4 w-4 text-nutrition" />
            <span>Repas enregistrés ({meals.length})</span>
          </h2>
        </div>

        {/* Loading Skeletons */}
        {isLoadingMeals && (
          <div className="space-y-3">
            <Skeleton className="h-24 w-full rounded-2xl" />
            <Skeleton className="h-24 w-full rounded-2xl" />
          </div>
        )}

        {/* Empty State */}
        {!isLoadingMeals && !isErrorMeals && meals.length === 0 && (
          <EmptyState
            icon={Utensils}
            title="Aucun repas enregistré pour cette journée"
            description="Prenez votre plat en photo pour ajouter automatiquement vos aliments et macronutriments."
            action={{
              label: "Analyser un repas",
              onClick: () => (window.location.href = "/nutrition/analyze"),
            }}
          />
        )}

        {/* Meals Cards List */}
        {!isLoadingMeals && meals.length > 0 && (
          <div className="space-y-3">
            {sortedMeals.map((meal) => {
              const meta = mealTypeLabels[meal.mealType] || {
                label: "Repas",
                time: "12h00",
                color: "text-foreground bg-muted border-border",
              };

              const pMeal = Math.round(
                meal.items.reduce((acc, it) => acc + (it.protein || 0), 0)
              );
              const gMeal = Math.round(
                meal.items.reduce((acc, it) => acc + (it.carbs || 0), 0)
              );
              const lMeal = Math.round(meal.items.reduce((acc, it) => acc + (it.fat || 0), 0));

              return (
                <div
                  key={meal.id}
                  className="group rounded-2xl border border-border bg-card p-4 sm:p-5 shadow-sm transition-all hover:border-nutrition/40 hover:shadow-md flex flex-col sm:flex-row sm:items-center justify-between gap-4"
                  data-testid={`journal-meal-card-${meal.id}`}
                >
                  <div className="flex items-start sm:items-center gap-4">
                    {/* Meal Photo Thumbnail */}
                    <div className="relative h-16 w-16 sm:h-20 sm:w-20 rounded-xl overflow-hidden bg-muted shrink-0 border border-border/40">
                      <Image
                        src={
                          meal.imageUrl ||
                          "https://images.unsplash.com/photo-1546069901-ba9599a7e63c?q=80&w=300&auto=format&fit=crop"
                        }
                        alt={meta.label}
                        fill
                        className="object-cover"
                      />
                    </div>

                    {/* Meal Info */}
                    <div className="space-y-1">
                      <div className="flex items-center gap-2">
                        <span
                          className={cn(
                            "px-2.5 py-0.5 rounded-full text-[11px] font-bold border",
                            meta.color
                          )}
                        >
                          {meta.label}
                        </span>
                        <span className="text-xs text-muted-foreground flex items-center gap-1">
                          <Clock className="h-3 w-3" />
                          <span>{meta.time}</span>
                        </span>
                      </div>

                      <h3 className="font-bold text-sm sm:text-base text-foreground">
                        {meal.items.map((i) => i.name).join(", ")}
                      </h3>

                      <p className="text-xs text-muted-foreground tabular-nums">
                        {pMeal}g P · {gMeal}g G · {lMeal}g L
                      </p>
                    </div>
                  </div>

                  {/* Calories & Action Buttons */}
                  <div className="flex items-center justify-between sm:justify-end gap-4 pt-2 sm:pt-0 border-t sm:border-t-0 border-border/40">
                    <div className="text-left sm:text-right">
                      <span className="text-lg sm:text-xl font-extrabold text-foreground tabular-nums">
                        {meal.totalCalories} kcal
                      </span>
                    </div>

                    <div className="flex items-center gap-1">
                      <button
                        type="button"
                        onClick={() => setMealToDelete(meal)}
                        className="p-2 text-muted-foreground hover:text-destructive hover:bg-destructive/10 rounded-lg transition-colors"
                        title="Supprimer ce repas"
                        aria-label="Supprimer ce repas"
                        data-testid={`journal-delete-meal-button-${meal.id}`}
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>

      {/* ======================================================== */}
      {/* 3. FLOATING ACTION BUTTON ("+ Analyser un repas")         */}
      {/* ======================================================== */}
      <Link href="/nutrition/analyze" className="fixed bottom-20 md:bottom-8 right-6 z-40">
        <Button
          variant="nutrition"
          size="lg"
          className="rounded-full shadow-2xl gap-2 font-bold px-6 py-6 text-sm hover:scale-105 active:scale-95 transition-transform"
          data-testid="journal-floating-analyze-button"
        >
          <Camera className="h-5 w-5" />
          <span>+ Analyser un repas</span>
        </Button>
      </Link>

      {/* Boîte modale de confirmation pour suppression */}
      <ConfirmDialog
        isOpen={!!mealToDelete}
        title="Supprimer ce repas ?"
        description="Cette action retirera le repas de votre journal et recalculera vos macronutriments pour la journée."
        confirmLabel="Supprimer"
        cancelLabel="Annuler"
        isLoading={deleteMutation.isPending}
        onConfirm={() => {
          if (mealToDelete) {
            deleteMutation.mutate(mealToDelete.id);
            setMealToDelete(null);
          }
        }}
        onCancel={() => setMealToDelete(null)}
      />
    </div>
  );
}
