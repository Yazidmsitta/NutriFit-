"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import * as z from "zod";
import {
  TrendingDown,
  Dumbbell,
  Scale,
  HeartPulse,
  ArrowRight,
  ArrowLeft,
  Check,
  Flame,
  Activity,
  Sparkles,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent } from "@/components/ui/card";
import { useAuth } from "@/hooks/useAuth";
import { useToast } from "@/components/ui/toast";
import { FitnessGoal } from "@/types";
import { cn } from "@/lib/utils";

// Schéma Zod pour le formulaire d'onboarding
const onboardingSchema = z.object({
  age: z.coerce
    .number({ invalid_type_error: "Veuillez entrer un âge valide" })
    .min(13, "L'âge minimum est de 13 ans")
    .max(110, "Veuillez entrer un âge valide"),
  height: z.coerce
    .number({ invalid_type_error: "Veuillez entrer une taille valide" })
    .min(100, "La taille minimum est de 100 cm")
    .max(250, "Veuillez entrer une taille valide en cm"),
  weight: z.coerce
    .number({ invalid_type_error: "Veuillez entrer un poids valide" })
    .min(30, "Le poids minimum est de 30 kg")
    .max(300, "Veuillez entrer un poids valide en kg"),
  goal: z.enum(["WEIGHT_LOSS", "MUSCLE_GAIN", "MAINTENANCE", "FITNESS"], {
    required_error: "Veuillez choisir un objectif principal",
  }),
});

type OnboardingFormData = z.infer<typeof onboardingSchema>;

const goalsList = [
  {
    id: "WEIGHT_LOSS" as FitnessGoal,
    title: "Perte de poids",
    subtitle: "Déficit calorique modéré & brûlage des graisses",
    icon: TrendingDown,
    color: "text-blue-600 dark:text-blue-400",
    borderActive: "border-primary bg-primary/5",
  },
  {
    id: "MUSCLE_GAIN" as FitnessGoal,
    title: "Prise de masse",
    subtitle: "Surplus protéiné & développement musculaire",
    icon: Dumbbell,
    color: "text-emerald-600 dark:text-emerald-400",
    borderActive: "border-secondary bg-secondary/5",
  },
  {
    id: "MAINTENANCE" as FitnessGoal,
    title: "Maintien",
    subtitle: "Équilibre métabolique & stabilité pondérale",
    icon: Scale,
    color: "text-purple-600 dark:text-purple-400",
    borderActive: "border-tertiary bg-tertiary/5",
  },
  {
    id: "FITNESS" as FitnessGoal,
    title: "Remise en forme",
    subtitle: "Endurance cardio, tonus & vitalité générale",
    icon: HeartPulse,
    color: "text-amber-600 dark:text-amber-400",
    borderActive: "border-amber-500 bg-amber-500/5",
  },
];

export default function OnboardingPage() {
  const router = useRouter();
  const { updateProfile } = useAuth();
  const { showToast } = useToast();

  const [currentStep, setCurrentStep] = useState<1 | 2 | 3>(1);

  const {
    register,
    handleSubmit,
    watch,
    setValue,
    trigger,
    formState: { errors, isSubmitting },
  } = useForm<OnboardingFormData>({
    resolver: zodResolver(onboardingSchema),
    defaultValues: {
      age: 25,
      height: 175,
      weight: 70,
      goal: "WEIGHT_LOSS",
    },
    mode: "onChange",
  });

  const age = watch("age");
  const height = watch("height");
  const weight = watch("weight");
  const selectedGoal = watch("goal");

  // Calcul dynamique des besoins estimés (Formule Mifflin-St Jeor)
  const calculateNeeds = () => {
    const safeWeight = Number(weight) || 70;
    const safeHeight = Number(height) || 175;
    const safeAge = Number(age) || 25;

    // Métabolisme de base (BMR)
    let bmr = 10 * safeWeight + 6.25 * safeHeight - 5 * safeAge + 5;
    // Multiplicateur activité modérée (1.4)
    let tdee = bmr * 1.4;

    let targetCalories = Math.round(tdee);
    let protein = Math.round(safeWeight * 2); // 2g/kg
    let fat = Math.round((targetCalories * 0.25) / 9); // 25% lipides
    let carbs = Math.max(Math.round((targetCalories - (protein * 4 + fat * 9)) / 4), 50);

    if (selectedGoal === "WEIGHT_LOSS") {
      targetCalories = Math.round(tdee - 400);
      protein = Math.round(safeWeight * 2.2);
      fat = Math.round((targetCalories * 0.25) / 9);
      carbs = Math.max(Math.round((targetCalories - (protein * 4 + fat * 9)) / 4), 40);
    } else if (selectedGoal === "MUSCLE_GAIN") {
      targetCalories = Math.round(tdee + 350);
      protein = Math.round(safeWeight * 2);
      fat = Math.round((targetCalories * 0.25) / 9);
      carbs = Math.max(Math.round((targetCalories - (protein * 4 + fat * 9)) / 4), 60);
    }

    return {
      calories: targetCalories,
      protein,
      carbs,
      fat,
    };
  };

  const computedNeeds = calculateNeeds();

  const handleNextStep = async () => {
    if (currentStep === 1) {
      const isValid = await trigger(["age", "height", "weight"]);
      if (isValid) setCurrentStep(2);
    } else if (currentStep === 2) {
      const isValid = await trigger("goal");
      if (isValid) setCurrentStep(3);
    }
  };

  const handlePrevStep = () => {
    if (currentStep > 1) {
      setCurrentStep((prev) => (prev - 1) as 1 | 2);
    }
  };

  const onSubmit = async (data: OnboardingFormData) => {
    try {
      await updateProfile({
        age: Number(data.age),
        height: Number(data.height),
        weight: Number(data.weight),
        goal: data.goal,
        dailyCalories: computedNeeds.calories,
        dailyProtein: computedNeeds.protein,
        dailyCarbs: computedNeeds.carbs,
        dailyFat: computedNeeds.fat,
      });

      showToast({
        type: "success",
        title: "Profil configuré !",
        description: "Vos objectifs et macronutriments sont synchronisés.",
      });

      router.push("/dashboard");
      router.refresh();
    } catch (err: any) {
      const msg = err.response?.data?.message || err.message || "Erreur de synchronisation";
      showToast({
        type: "error",
        title: "Échec de sauvegarde",
        description: msg,
      });
    }
  };

  return (
    <div className="min-h-[calc(100vh-8rem)] flex items-center justify-center p-4 sm:p-6">
      <Card className="w-full max-w-2xl shadow-2xl border-border/80">
        <CardContent className="p-6 sm:p-10">
          {/* Stepper Header */}
          <div className="flex items-center justify-between mb-8" aria-label="Étapes d'onboarding">
            {/* Step 1 indicator */}
            <div className="flex items-center gap-2.5">
              <span
                className={cn(
                  "w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold transition-all",
                  currentStep >= 1
                    ? "brand-gradient text-white shadow-sm"
                    : "bg-muted text-muted-foreground"
                )}
                data-testid="onboarding-step-indicator-1"
              >
                {currentStep > 1 ? <Check className="h-4 w-4" /> : "1"}
              </span>
              <span
                className={cn(
                  "text-xs sm:text-sm font-semibold",
                  currentStep === 1 ? "text-foreground" : "text-muted-foreground"
                )}
              >
                Mesures
              </span>
            </div>

            <div
              className={cn(
                "flex-1 h-0.5 mx-3 transition-colors",
                currentStep > 1 ? "bg-secondary" : "bg-border"
              )}
            />

            {/* Step 2 indicator */}
            <div className="flex items-center gap-2.5">
              <span
                className={cn(
                  "w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold transition-all",
                  currentStep >= 2
                    ? "brand-gradient text-white shadow-sm"
                    : "bg-muted text-muted-foreground border border-border"
                )}
                data-testid="onboarding-step-indicator-2"
              >
                {currentStep > 2 ? <Check className="h-4 w-4" /> : "2"}
              </span>
              <span
                className={cn(
                  "text-xs sm:text-sm font-semibold",
                  currentStep === 2 ? "text-foreground" : "text-muted-foreground"
                )}
              >
                Objectif
              </span>
            </div>

            <div
              className={cn(
                "flex-1 h-0.5 mx-3 transition-colors",
                currentStep > 2 ? "bg-primary" : "bg-border"
              )}
            />

            {/* Step 3 indicator */}
            <div className="flex items-center gap-2.5">
              <span
                className={cn(
                  "w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold transition-all",
                  currentStep === 3
                    ? "brand-gradient text-white shadow-sm"
                    : "bg-muted text-muted-foreground border border-border"
                )}
                data-testid="onboarding-step-indicator-3"
              >
                3
              </span>
              <span
                className={cn(
                  "text-xs sm:text-sm font-semibold",
                  currentStep === 3 ? "text-foreground" : "text-muted-foreground"
                )}
              >
                Besoins
              </span>
            </div>
          </div>

          <div className="mb-6 space-y-1">
            <h1 className="text-2xl font-bold tracking-tight text-foreground">
              {currentStep === 1 && "Vos mensurations physiques"}
              {currentStep === 2 && "Définissez votre priorité"}
              {currentStep === 3 && "Votre plan nutritionnel personnalisé"}
            </h1>
            <p className="text-sm text-muted-foreground">
              {currentStep === 1 &&
                "Ces données permettent à l'IA d'estimer précisément votre métabolisme de base."}
              {currentStep === 2 &&
                "Choisissez le but principal qui orientera vos apports et exercices de coaching."}
              {currentStep === 3 &&
                "Voici les cibles calculées automatiquement. Vous pourrez les ajuster à tout moment."}
            </p>
          </div>

          <form onSubmit={handleSubmit(onSubmit)}>
            {/* STEP 1: ÂGE, TAILLE, POIDS */}
            {currentStep === 1 && (
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-5 animate-in fade-in-50 duration-200">
                <div className="space-y-1.5">
                  <label htmlFor="age" className="text-xs font-semibold text-foreground">
                    Âge (années)
                  </label>
                  <Input
                    id="age"
                    type="number"
                    min={13}
                    max={110}
                    data-testid="onboarding-age-input"
                    {...register("age")}
                    aria-invalid={!!errors.age}
                  />
                  {errors.age && (
                    <p className="text-xs text-destructive mt-1" data-testid="onboarding-age-error">
                      {errors.age.message}
                    </p>
                  )}
                </div>

                <div className="space-y-1.5">
                  <label htmlFor="height" className="text-xs font-semibold text-foreground">
                    Taille (cm)
                  </label>
                  <Input
                    id="height"
                    type="number"
                    min={100}
                    max={250}
                    data-testid="onboarding-height-input"
                    {...register("height")}
                    aria-invalid={!!errors.height}
                  />
                  {errors.height && (
                    <p
                      className="text-xs text-destructive mt-1"
                      data-testid="onboarding-height-error"
                    >
                      {errors.height.message}
                    </p>
                  )}
                </div>

                <div className="space-y-1.5">
                  <label htmlFor="weight" className="text-xs font-semibold text-foreground">
                    Poids (kg)
                  </label>
                  <Input
                    id="weight"
                    type="number"
                    min={30}
                    max={300}
                    data-testid="onboarding-weight-input"
                    {...register("weight")}
                    aria-invalid={!!errors.weight}
                  />
                  {errors.weight && (
                    <p
                      className="text-xs text-destructive mt-1"
                      data-testid="onboarding-weight-error"
                    >
                      {errors.weight.message}
                    </p>
                  )}
                </div>
              </div>
            )}

            {/* STEP 2: OBJECTIF CARDS */}
            {currentStep === 2 && (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 animate-in fade-in-50 duration-200">
                {goalsList.map((g) => {
                  const Icon = g.icon;
                  const isSelected = selectedGoal === g.id;

                  return (
                    <button
                      key={g.id}
                      type="button"
                      onClick={() => setValue("goal", g.id, { shouldValidate: true })}
                      data-testid={`onboarding-goal-${g.id.toLowerCase()}`}
                      className={cn(
                        "p-4 rounded-xl border text-left flex items-start gap-3.5 transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                        isSelected
                          ? cn(g.borderActive, "border-2 shadow-sm")
                          : "border-border hover:border-border/80 bg-card hover:bg-muted/40"
                      )}
                    >
                      <div
                        className={cn(
                          "p-2.5 rounded-xl shrink-0 mt-0.5",
                          isSelected ? "bg-card shadow-sm" : "bg-muted/70"
                        )}
                      >
                        <Icon className={cn("h-5 w-5", g.color)} aria-hidden="true" />
                      </div>
                      <div className="space-y-1">
                        <div className="flex items-center justify-between">
                          <p className="text-sm font-semibold text-foreground">{g.title}</p>
                          {isSelected && (
                            <div className="h-2 w-2 rounded-full bg-primary shrink-0" />
                          )}
                        </div>
                        <p className="text-xs text-muted-foreground leading-relaxed">{g.subtitle}</p>
                      </div>
                    </button>
                  );
                })}
              </div>
            )}

            {/* STEP 3: BESOINS ESTIMÉS */}
            {currentStep === 3 && (
              <div className="space-y-6 animate-in fade-in-50 duration-200">
                <div className="rounded-2xl border border-border/80 bg-muted/40 p-5">
                  <div className="flex items-center gap-2 mb-4 text-xs font-semibold text-foreground">
                    <Sparkles className="h-4 w-4 text-primary" />
                    <span>Calculé selon votre métabolisme</span>
                  </div>

                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-center">
                    <div className="p-3 rounded-xl bg-card border border-border/60">
                      <p className="text-[11px] font-medium text-muted-foreground">Calories</p>
                      <p
                        className="text-lg font-bold text-amber-500 tabular-nums mt-1"
                        data-testid="onboarding-result-calories"
                      >
                        {computedNeeds.calories} kcal
                      </p>
                    </div>

                    <div className="p-3 rounded-xl bg-card border border-border/60">
                      <p className="text-[11px] font-medium text-muted-foreground">Protéines</p>
                      <p
                        className="text-lg font-bold text-emerald-600 dark:text-emerald-400 tabular-nums mt-1"
                        data-testid="onboarding-result-protein"
                      >
                        {computedNeeds.protein} g
                      </p>
                    </div>

                    <div className="p-3 rounded-xl bg-card border border-border/60">
                      <p className="text-[11px] font-medium text-muted-foreground">Glucides</p>
                      <p
                        className="text-lg font-bold text-blue-600 dark:text-blue-400 tabular-nums mt-1"
                        data-testid="onboarding-result-carbs"
                      >
                        {computedNeeds.carbs} g
                      </p>
                    </div>

                    <div className="p-3 rounded-xl bg-card border border-border/60">
                      <p className="text-[11px] font-medium text-muted-foreground">Lipides</p>
                      <p
                        className="text-lg font-bold text-purple-600 dark:text-purple-400 tabular-nums mt-1"
                        data-testid="onboarding-result-fat"
                      >
                        {computedNeeds.fat} g
                      </p>
                    </div>
                  </div>
                </div>

                <div className="rounded-xl border border-primary/20 bg-primary/5 p-4 flex items-center gap-3">
                  <Activity className="h-5 w-5 text-primary shrink-0" />
                  <p className="text-xs text-muted-foreground">
                    Ces valeurs serviront de repères quotidiens dans votre journal nutritionnel et
                    seront ajustées au fil de vos progrès.
                  </p>
                </div>
              </div>
            )}

            {/* Navigation Buttons */}
            <div className="mt-8 flex items-center justify-between pt-4 border-t border-border/40">
              {currentStep > 1 ? (
                <Button
                  type="button"
                  variant="outline"
                  onClick={handlePrevStep}
                  data-testid="onboarding-prev-button"
                  className="gap-2"
                >
                  <ArrowLeft className="h-4 w-4" />
                  <span>Précédent</span>
                </Button>
              ) : (
                <div />
              )}

              {currentStep < 3 ? (
                <Button
                  type="button"
                  variant="gradient"
                  onClick={handleNextStep}
                  data-testid="onboarding-next-button"
                  className="gap-2"
                >
                  <span>Continuer</span>
                  <ArrowRight className="h-4 w-4" />
                </Button>
              ) : (
                <Button
                  type="submit"
                  variant="gradient"
                  isLoading={isSubmitting}
                  data-testid="onboarding-finish-button"
                  className="gap-2"
                >
                  <span>Accéder à mon tableau de bord</span>
                  <ArrowRight className="h-4 w-4" />
                </Button>
              )}
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}

