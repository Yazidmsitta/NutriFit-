"use client";

import React, { useState } from "react";
import Link from "next/link";
import { PageHeader } from "@/components/ui/page-header";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { MacroRing } from "@/components/ui/macro-ring";
import { EmptyState } from "@/components/ui/empty-state";
import { Utensils, Plus, Calendar, Camera, Flame } from "lucide-react";

export default function NutritionJournalPage() {
  const [selectedDate] = useState(new Date().toLocaleDateString("fr-FR", {
    weekday: "long",
    day: "numeric",
    month: "long",
  }));

  // Repas enregistrés
  const meals = [
    {
      id: "m-1",
      name: "Déjeuner équilibré",
      time: "12:45",
      type: "LUNCH",
      calories: 640,
      protein: 54,
      carbs: 62,
      fat: 18,
      items: [
        { name: "Blanc de poulet grillé", grams: 150, kcal: 248 },
        { name: "Riz basmati cuit", grams: 180, kcal: 234 },
        { name: "Avocat & Brocolis", grams: 110, kcal: 158 },
      ],
    },
  ];

  const totalCalories = meals.reduce((acc, m) => acc + m.calories, 0);
  const totalProtein = meals.reduce((acc, m) => acc + m.protein, 0);
  const totalCarbs = meals.reduce((acc, m) => acc + m.carbs, 0);
  const totalFat = meals.reduce((acc, m) => acc + m.fat, 0);

  return (
    <div className="space-y-8 animate-in fade-in-50 duration-300">
      <PageHeader
        title="Journal Alimentaire"
        description="Suivi quotidien de vos repas, répartition des calories et respect de vos objectifs."
        badge={selectedDate}
        badgeVariant="nutrition"
        action={
          <Link href="/nutrition/analyze">
            <Button variant="nutrition" className="gap-2 text-xs font-bold" data-testid="journal-scan-meal-button">
              <Camera className="h-4 w-4" />
              <span>Scanner un repas</span>
            </Button>
          </Link>
        }
      />

      {/* Résumé du jour */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Objectifs caloriques du jour</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="flex flex-wrap items-center justify-around gap-6 py-2">
            <MacroRing label="Calories" current={totalCalories} target={2000} unit="kcal" color="#F59E0B" size={110} />
            <MacroRing label="Protéines" current={totalProtein} target={140} unit="g" color="#16A34A" size={110} />
            <MacroRing label="Glucides" current={totalCarbs} target={200} unit="g" color="#0B5ED7" size={110} />
            <MacroRing label="Lipides" current={totalFat} target={65} unit="g" color="#6D28D9" size={110} />
          </div>
        </CardContent>
      </Card>

      {/* Repas de la journée */}
      <div className="space-y-4">
        <h3 className="text-sm font-bold text-foreground">Repas enregistrés</h3>

        {meals.map((meal) => (
          <Card key={meal.id} className="overflow-hidden">
            <CardContent className="p-5 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <span className="font-bold text-base text-foreground">{meal.name}</span>
                  <span className="text-xs text-muted-foreground font-medium">({meal.time})</span>
                </div>
                <div className="flex flex-wrap gap-2 text-xs text-muted-foreground">
                  {meal.items.map((it, idx) => (
                    <span key={idx} className="bg-muted px-2 py-0.5 rounded-md font-medium">
                      {it.name} ({it.grams}g)
                    </span>
                  ))}
                </div>
              </div>

              <div className="text-right shrink-0">
                <span className="text-lg font-bold text-foreground tabular-nums">{meal.calories} kcal</span>
                <span className="text-xs text-muted-foreground block">
                  {meal.protein}g P · {meal.carbs}g G · {meal.fat}g L
                </span>
              </div>
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}

