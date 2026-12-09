"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import * as z from "zod";
import {
  User as UserIcon,
  Mail,
  Shield,
  Scale,
  Ruler,
  Calendar,
  TrendingDown,
  Dumbbell,
  HeartPulse,
  Flame,
  LogOut,
  RotateCcw,
  Check,
  Save,
  Activity,
  Sparkles,
  Info,
} from "lucide-react";

import { useAuth } from "@/hooks/useAuth";
import { useToast } from "@/components/ui/toast";
import { PageHeader } from "@/components/ui/page-header";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import { FitnessGoal, UserProfile } from "@/types";
import { cn } from "@/lib/utils";

const profileSchema = z.object({
  age: z.coerce
    .number({ invalid_type_error: "Veuillez entrer un âge valide" })
    .min(13, "L'âge minimum est de 13 ans")
    .max(120, "Veuillez entrer un âge valide"),
  height: z.coerce
    .number({ invalid_type_error: "Veuillez entrer une taille valide" })
    .min(100, "La taille minimum est de 100 cm")
    .max(250, "Veuillez entrer une taille valide en cm"),
  weight: z.coerce
    .number({ invalid_type_error: "Veuillez entrer un poids valide" })
    .min(30, "Le poids minimum est de 30 kg")
    .max(300, "Veuillez entrer un poids valide en kg"),
  goal: z.enum(["WEIGHT_LOSS", "MUSCLE_GAIN", "MAINTENANCE", "FITNESS"], {
    required_error: "Veuillez choisir un objectif",
  }),
});

type ProfileFormData = z.infer<typeof profileSchema>;

const goalsList = [
  {
    id: "WEIGHT_LOSS" as FitnessGoal,
    title: "Perte de poids",
    subtitle: "Déficit modéré & brûlage des graisses",
    icon: TrendingDown,
    color: "text-blue-600 dark:text-blue-400",
    borderActive: "border-primary bg-primary/5",
  },
  {
    id: "MUSCLE_GAIN" as FitnessGoal,
    title: "Prise de masse",
    subtitle: "Surplus calorique & synthèse musculaire",
    icon: Dumbbell,
    color: "text-emerald-600 dark:text-emerald-400",
    borderActive: "border-secondary bg-secondary/5",
  },
  {
    id: "MAINTENANCE" as FitnessGoal,
    title: "Maintien",
    subtitle: "Équilibre métabolique & stabilité",
    icon: Scale,
    color: "text-purple-600 dark:text-purple-400",
    borderActive: "border-tertiary bg-tertiary/5",
  },
  {
    id: "FITNESS" as FitnessGoal,
    title: "Remise en forme",
    subtitle: "Endurance cardio, tonus & vitalité",
    icon: HeartPulse,
    color: "text-amber-600 dark:text-amber-400",
    borderActive: "border-amber-500 bg-amber-500/5",
  },
];

export default function ProfilePage() {
  const router = useRouter();
  const { user, updateProfile, logout } = useAuth();
  const { showToast } = useToast();

  const [isLogoutDialogOpen, setIsLogoutDialogOpen] = useState(false);
  const [isLoggingOut, setIsLoggingOut] = useState(false);

  const profile = user?.profile;

  // Calcul automatique IMC
  const heightInMeters = (profile?.height || 175) / 100;
  const bmi = (profile?.weight || 70) / (heightInMeters * heightInMeters);
  const roundedBmi = Math.round(bmi * 10) / 10;

  const getBmiCategory = (val: number) => {
    if (val < 18.5) return { label: "Poids insuffisant", color: "text-amber-500" };
    if (val < 25) return { label: "Corpulence normale", color: "text-emerald-500" };
    if (val < 30) return { label: "Surpoids", color: "text-orange-500" };
    return { label: "Obésité", color: "text-red-500" };
  };

  const bmiInfo = getBmiCategory(roundedBmi);

  const {
    register,
    handleSubmit,
    watch,
    setValue,
    formState: { errors, isSubmitting, isDirty },
  } = useForm<ProfileFormData>({
    resolver: zodResolver(profileSchema),
    defaultValues: {
      age: profile?.age || 28,
      height: profile?.height || 178,
      weight: profile?.weight || 74,
      goal: profile?.goal || "FITNESS",
    },
  });

  const selectedGoal = watch("goal");

  const onSubmit = async (data: ProfileFormData) => {
    try {
      // Calcul des besoins caloriques indicatifs
      let baseCalories = 2000;
      if (data.goal === "WEIGHT_LOSS") baseCalories = Math.round(data.weight * 24);
      else if (data.goal === "MUSCLE_GAIN") baseCalories = Math.round(data.weight * 32);
      else if (data.goal === "MAINTENANCE") baseCalories = Math.round(data.weight * 28);
      else baseCalories = Math.round(data.weight * 26);

      const protein = Math.round(data.weight * 2);
      const fat = Math.round((baseCalories * 0.25) / 9);
      const carbs = Math.round((baseCalories - (protein * 4 + fat * 9)) / 4);

      const updatedPayload: UserProfile = {
        ...profile,
        age: data.age,
        height: data.height,
        weight: data.weight,
        goal: data.goal,
        dailyCalories: baseCalories,
        dailyProtein: protein,
        dailyCarbs: carbs,
        dailyFat: fat,
      };

      await updateProfile(updatedPayload);

      showToast({
        type: "success",
        title: "Profil mis à jour",
        description: "Vos paramètres et objectifs nutritionnels ont été réajustés avec succès.",
      });
    } catch (error: any) {
      showToast({
        type: "error",
        title: "Erreur",
        description: error.message || "Impossible de sauvegarder les modifications.",
      });
    }
  };

  const handleConfirmLogout = async () => {
    setIsLoggingOut(true);
    try {
      await logout();
    } catch (error) {
      setIsLoggingOut(false);
      setIsLogoutDialogOpen(false);
    }
  };

  return (
    <div className="mx-auto max-w-5xl space-y-8 animate-in fade-in-50 duration-300">
      {/* ── En-tête Profil ── */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-border pb-6">
        <div className="flex items-center gap-4">
          <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-ink-900 font-display text-2xl font-bold text-lime-400 dark:bg-lime-400 dark:text-ink-900">
            {(user?.firstName?.[0] || user?.name?.[0] || "A").toUpperCase()}
          </div>
          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-foreground" data-testid="profile-user-name">
                {user?.firstName ? `${user.firstName} ${user.lastName || ""}` : user?.name || "Athlète"}
              </h1>
              <span className="rounded-full bg-lime-400 px-2.5 py-0.5 text-xs font-semibold text-ink-900">
                {user?.role === "ADMIN" ? "Administrateur" : "Membre"}
              </span>
            </div>
            <p className="text-sm text-muted-foreground flex items-center gap-1.5 mt-0.5">
              <Mail className="h-3.5 w-3.5" />
              <span>{user?.email || "utilisateur@smartnutrifit.fr"}</span>
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <Button
            variant="outline"
            className="gap-2 text-destructive hover:bg-destructive/10 hover:text-destructive border-destructive/20"
            onClick={() => setIsLogoutDialogOpen(true)}
            data-testid="profile-logout-button"
          >
            <LogOut className="h-4 w-4" />
            <span>Déconnexion</span>
          </Button>
        </div>
      </div>

      {/* ── Métriques Rapides & IMC ── */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <Card className="p-4 rounded-2xl shadow-sm">
          <div className="flex items-center justify-between mb-1">
            <span className="text-xs font-semibold text-muted-foreground">Poids actuel</span>
            <Scale className="h-4 w-4 text-muted-foreground" />
          </div>
          <p className="text-2xl font-extrabold text-foreground tabular-nums">
            {profile?.weight || 74} <span className="text-sm font-medium text-muted-foreground">kg</span>
          </p>
        </Card>

        <Card className="p-4 rounded-2xl shadow-sm">
          <div className="flex items-center justify-between mb-1">
            <span className="text-xs font-semibold text-muted-foreground">Taille</span>
            <Ruler className="h-4 w-4 text-muted-foreground" />
          </div>
          <p className="text-2xl font-extrabold text-foreground tabular-nums">
            {profile?.height || 178} <span className="text-sm font-medium text-muted-foreground">cm</span>
          </p>
        </Card>

        <Card className="p-4 rounded-2xl shadow-sm">
          <div className="flex items-center justify-between mb-1">
            <span className="text-xs font-semibold text-muted-foreground">Âge</span>
            <Calendar className="h-4 w-4 text-muted-foreground" />
          </div>
          <p className="text-2xl font-extrabold text-foreground tabular-nums">
            {profile?.age || 28} <span className="text-sm font-medium text-muted-foreground">ans</span>
          </p>
        </Card>

        <Card className="p-4 rounded-2xl shadow-sm">
          <div className="flex items-center justify-between mb-1">
            <span className="text-xs font-semibold text-muted-foreground">Indice IMC</span>
            <Activity className="h-4 w-4 text-muted-foreground" />
          </div>
          <div className="flex items-baseline gap-2">
            <p className="text-2xl font-extrabold text-foreground tabular-nums">
              {roundedBmi}
            </p>
            <span className={cn("text-xs font-bold", bmiInfo.color)}>
              {bmiInfo.label}
            </span>
          </div>
        </Card>
      </div>

      {/* ── Cibles Nutritionnelles Actuelles ── */}
      <Card className="rounded-2xl shadow-sm">
        <CardHeader className="pb-2">
          <CardTitle className="text-base font-bold flex items-center gap-2">
            <Flame className="h-5 w-5 text-muted-foreground" />
            <span>Objectifs nutritionnels quotidiens</span>
          </CardTitle>
          <CardDescription className="text-xs">
            Calculés automatiquement en fonction de votre morphologie et de votre objectif.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <TargetTiles
            calories={profile?.dailyCalories || 2000}
            protein={profile?.dailyProtein || 140}
            carbs={profile?.dailyCarbs || 200}
            fat={profile?.dailyFat || 65}
          />
        </CardContent>
      </Card>

      {/* ── Formulaire d'édition des paramètres physiques ── */}
      <Card className="rounded-2xl shadow-sm">
        <CardHeader className="pb-4">
          <CardTitle className="text-base font-bold flex items-center gap-2">
            <UserIcon className="h-5 w-5 text-primary" />
            <span>Modifier mes paramètres & objectifs</span>
          </CardTitle>
          <CardDescription className="text-xs">
            Ajustez vos mensurations ou votre objectif pour recalculer vos besoins caloriques.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-6" noValidate>
            {/* Mensurations */}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div className="space-y-1.5">
                <label htmlFor="age" className="text-xs font-semibold text-foreground">
                  Âge (ans)
                </label>
                <Input
                  id="age"
                  type="number"
                  min={13}
                  max={120}
                  {...register("age")}
                  data-testid="profile-age-input"
                  aria-invalid={!!errors.age}
                />
                {errors.age && (
                  <p className="text-xs text-destructive">{errors.age.message}</p>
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
                  {...register("height")}
                  data-testid="profile-height-input"
                  aria-invalid={!!errors.height}
                />
                {errors.height && (
                  <p className="text-xs text-destructive">{errors.height.message}</p>
                )}
              </div>

              <div className="space-y-1.5">
                <label htmlFor="weight" className="text-xs font-semibold text-foreground">
                  Poids (kg)
                </label>
                <Input
                  id="weight"
                  type="number"
                  step="0.5"
                  min={30}
                  max={300}
                  {...register("weight")}
                  data-testid="profile-weight-input"
                  aria-invalid={!!errors.weight}
                />
                {errors.weight && (
                  <p className="text-xs text-destructive">{errors.weight.message}</p>
                )}
              </div>
            </div>

            {/* Objectif principal */}
            <div className="space-y-2">
              <label className="text-xs font-semibold text-foreground">
                Objectif principal
              </label>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {goalsList.map((g) => {
                  const Icon = g.icon;
                  const isSelected = selectedGoal === g.id;
                  return (
                    <button
                      key={g.id}
                      type="button"
                      onClick={() => setValue("goal", g.id, { shouldDirty: true })}
                      className={cn(
                        "flex items-start gap-3 p-3.5 rounded-xl border text-left transition-all",
                        isSelected
                          ? "border-foreground bg-muted/60 ring-1 ring-foreground"
                          : "border-border hover:bg-muted/50"
                      )}
                      data-testid={`goal-option-${g.id}`}
                    >
                      <div
                        className={cn(
                          "flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border bg-card text-foreground",
                          isSelected && "border-transparent bg-lime-400 text-ink-900"
                        )}
                      >
                        <Icon className="h-5 w-5" />
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center justify-between">
                          <p className="text-xs font-bold text-foreground">{g.title}</p>
                          {isSelected && <Check className="h-4 w-4 text-foreground shrink-0" />}
                        </div>
                        <p className="text-[11px] text-muted-foreground mt-0.5">
                          {g.subtitle}
                        </p>
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Boutons d'action */}
            <div className="flex items-center justify-between pt-2 border-t border-border">
              <Link href="/onboarding">
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  className="gap-2 text-xs text-muted-foreground hover:text-foreground"
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  <span>Recommencer le questionnaire complet</span>
                </Button>
              </Link>

              <Button
                type="submit"
                variant="gradient"
                className="gap-2"
                isLoading={isSubmitting}
                data-testid="profile-save-button"
              >
                <Save className="h-4 w-4" />
                <span>Enregistrer les modifications</span>
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      {/* ── Dialog de Confirmation Déconnexion ── */}
      <ConfirmDialog
        isOpen={isLogoutDialogOpen}
        title="Se déconnecter"
        description="Êtes-vous certain de vouloir vous déconnecter de votre compte NutriFit ?"
        confirmLabel="Se déconnecter"
        cancelLabel="Annuler"
        variant="destructive"
        isLoading={isLoggingOut}
        onConfirm={handleConfirmLogout}
        onCancel={() => setIsLogoutDialogOpen(false)}
      />
    </div>
  );
}


/** Objectifs du jour : valeur cible et part de l'énergie apportée par chaque macro */
function TargetTiles({ calories, protein, carbs, fat }: { calories: number; protein: number; carbs: number; fat: number }) {
  const share = (kcal: number) => Math.round((kcal / calories) * 100);
  const items = [
    { label: "Protéines", value: protein, kcal: protein * 4, bar: "bg-lime-400" },
    { label: "Glucides", value: carbs, kcal: carbs * 4, bar: "bg-ink-900 dark:bg-ink-100" },
    { label: "Lipides", value: fat, kcal: fat * 9, bar: "bg-ink-400" },
  ];
  return (
    <div className="grid gap-3 py-2 sm:grid-cols-4">
      <div className="surface-ink rounded-2xl p-5">
        <p className="text-xs font-medium text-ink-300">Calories</p>
        <p className="mt-2 font-display text-3xl font-bold tabular-nums">
          {calories.toLocaleString("fr-FR")}
          <span className="ml-1 text-sm font-medium text-ink-300">kcal</span>
        </p>
        <p className="mt-3 text-xs text-ink-300">par jour</p>
      </div>
      {items.map((m) => (
        <div key={m.label} className="rounded-2xl border border-border p-5">
          <p className="text-xs font-medium text-muted-foreground">{m.label}</p>
          <p className="mt-2 font-display text-3xl font-bold tabular-nums">
            {m.value}
            <span className="ml-1 text-sm font-medium text-muted-foreground">g</span>
          </p>
          <div className="mt-3 h-1.5 rounded-full bg-muted">
            <div className={cn("h-1.5 rounded-full", m.bar)} style={{ width: `${Math.min(100, share(m.kcal))}%` }} />
          </div>
          <p className="mt-1.5 text-xs text-muted-foreground">{share(m.kcal)} % de l&apos;énergie</p>
        </div>
      ))}
    </div>
  );
}
