"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { PageHeader } from "@/components/ui/page-header";
import {
  MealCaptureStep,
  MealLoadingStep,
  MealResultsStep,
} from "@/components/features/nutrition";
import { nutritionApiService } from "@/services/nutrition";
import { FoodDetection } from "@/types";
import { useToast } from "@/components/ui/toast";
import { cn } from "@/lib/utils";

type Step = "capture" | "loading" | "results";

export default function AnalyzeMealPage() {
  const router = useRouter();
  const { showToast } = useToast();

  const [currentStep, setCurrentStep] = useState<Step>("capture");
  const [selectedImageFile, setSelectedImageFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [detectedItems, setDetectedItems] = useState<FoodDetection[]>([]);
  const [isValidating, setIsValidating] = useState(false);

  // Étape 1 : Photo capturée / sélectionnée
  const handleImageSelected = async (file: File, preview: string) => {
    setSelectedImageFile(file);
    setPreviewUrl(preview);
    setCurrentStep("loading");

    try {
      const formData = new FormData();
      formData.append("image", file);

      // Appel POST /api/meals/analyze (multipart)
      const result = await nutritionApiService.analyzeMeal(formData);

      if (!result.detections || result.detections.length === 0) {
        showToast({
          type: "error",
          title: "Aucun aliment détecté",
          description: "La caméra n'a pas pu identifier clairement d'aliments. Veuillez réessayer avec un meilleur éclairage.",
        });
        setCurrentStep("capture");
        return;
      }

      setDetectedItems(result.detections);
      setCurrentStep("results");
    } catch (error: any) {
      showToast({
        type: "error",
        title: "Échec de l'analyse",
        description: "Image illisible ou problème réseau avec le service de vision.",
      });
      setCurrentStep("capture");
    }
  };

  // Étape 3 : Validation et sauvegarde dans le journal
  const handleValidateMeal = async (finalItems: FoodDetection[]) => {
    setIsValidating(true);
    try {
      const todayIso = new Date().toISOString().split("T")[0];

      // POST /api/meals
      await nutritionApiService.saveMeal({
        date: todayIso,
        mealType: "LUNCH",
        items: finalItems.map((item) => ({
          name: item.name,
          calories: item.kcal,
          protein: item.protein,
          carbs: item.carbs,
          fat: item.fat,
          quantityInGrams: item.grams,
        })),
        imageUrl: previewUrl || undefined,
      });

      showToast({
        type: "success",
        title: "Repas enregistré !",
        description: "Votre repas et ses macronutriments ont été ajoutés à votre journal.",
      });

      // Redirection vers /journal
      router.push("/nutrition/journal");
    } catch (err: any) {
      showToast({
        type: "error",
        title: "Erreur",
        description: err.message || "Impossible de sauvegarder le repas.",
      });
    } finally {
      setIsValidating(false);
    }
  };

  const handleReset = () => {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setPreviewUrl(null);
    setSelectedImageFile(null);
    setDetectedItems([]);
    setCurrentStep("capture");
  };

  return (
    <div className="space-y-8 animate-in fade-in-50 duration-300">
      <PageHeader
        title="Analyse de repas par IA"
        description="Prenez votre assiette en photo pour détecter automatiquement les aliments et calculer vos macronutriments."
        badge={
          currentStep === "capture"
            ? "Étape 1 : Capture"
            : currentStep === "loading"
            ? "Étape 2 : Traitement Vision"
            : "Étape 3 : Résultats & Validation"
        }
        badgeVariant="nutrition"
      />

      {/* Stepper Progress Visual Bar */}
      <div className="flex items-center justify-center gap-3 max-w-sm mx-auto">
        <div
          className={cn(
            "h-2 flex-1 rounded-full transition-all duration-300",
            currentStep === "capture" || currentStep === "loading" || currentStep === "results"
              ? "bg-nutrition"
              : "bg-muted"
          )}
        />
        <div
          className={cn(
            "h-2 flex-1 rounded-full transition-all duration-300",
            currentStep === "loading" || currentStep === "results" ? "bg-nutrition" : "bg-muted"
          )}
        />
        <div
          className={cn(
            "h-2 flex-1 rounded-full transition-all duration-300",
            currentStep === "results" ? "bg-nutrition" : "bg-muted"
          )}
        />
      </div>

      {/* STEP 1: CAPTURE */}
      {currentStep === "capture" && (
        <MealCaptureStep onImageSelected={handleImageSelected} />
      )}

      {/* STEP 2: LOADING SCAN */}
      {currentStep === "loading" && previewUrl && (
        <MealLoadingStep imagePreviewUrl={previewUrl} />
      )}

      {/* STEP 3: RESULTS / CORRECTION */}
      {currentStep === "results" && previewUrl && (
        <MealResultsStep
          imagePreviewUrl={previewUrl}
          initialDetections={detectedItems}
          onValidateMeal={handleValidateMeal}
          onReset={handleReset}
          isValidating={isValidating}
        />
      )}
    </div>
  );
}

