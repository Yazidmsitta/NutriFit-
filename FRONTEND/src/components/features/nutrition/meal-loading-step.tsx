"use client";

import React, { useEffect, useState } from "react";
import Image from "next/image";
import { Sparkles, Clock, AlertTriangle } from "lucide-react";
import { ProgressBar } from "@/components/ui/progress-bar";

export interface MealLoadingStepProps {
  imagePreviewUrl: string;
}

export function MealLoadingStep({ imagePreviewUrl }: MealLoadingStepProps) {
  const [progress, setProgress] = useState(15);
  const [showWarning, setShowWarning] = useState(false);

  useEffect(() => {
    // Simulation progression
    const interval = setInterval(() => {
      setProgress((prev) => {
        if (prev >= 90) return 92;
        return prev + 15;
      });
    }, 600);

    // Alerte timeout si supérieur à 5 secondes
    const timeoutWarning = setTimeout(() => {
      setShowWarning(true);
    }, 5000);

    return () => {
      clearInterval(interval);
      clearTimeout(timeoutWarning);
    };
  }, []);

  return (
    <div className="max-w-md mx-auto rounded-3xl border border-border bg-card p-8 shadow-xl text-center space-y-6 animate-in zoom-in-95 duration-300">
      <div className="relative h-44 w-full rounded-2xl overflow-hidden shadow-inner bg-muted">
        <Image
          src={imagePreviewUrl}
          alt="Analyse en cours"
          fill
          className="object-cover blur-[2px] opacity-80"
        />
        {/* Scanning laser beam animation */}
        <div className="absolute inset-x-0 h-1 bg-gradient-to-r from-transparent via-nutrition to-transparent shadow-[0_0_15px_#16A34A] animate-[bounce_2s_infinite]" />
        <div className="absolute inset-0 flex items-center justify-center bg-black/30 backdrop-blur-[1px]">
          <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-nutrition text-white shadow-lg animate-pulse">
            <Sparkles className="h-7 w-7" />
          </div>
        </div>
      </div>

      <div className="space-y-2">
        <h3 className="text-lg font-bold text-foreground">
          Analyse par Vision Artificielle en cours...
        </h3>
        <p className="text-xs text-muted-foreground">
          Reconnaissance des ingrédients, segmentation et calcul des portions caloriques.
        </p>
      </div>

      <div className="space-y-2">
        <ProgressBar value={progress} size="md" variant="nutrition" showValue={false} />
        <span className="text-[11px] font-semibold text-muted-foreground">
          {progress < 50
            ? "Détection des contours et de la vaisselle..."
            : progress < 85
            ? "Identification des macronutriments..."
            : "Finalisation des estimations..."}
        </span>
      </div>

      {showWarning && (
        <div
          className="flex items-center gap-2 rounded-xl border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-600 dark:text-amber-400 text-left animate-in fade-in"
          data-testid="meal-timeout-warning"
        >
          <Clock className="h-4 w-4 shrink-0" />
          <span>
            Le traitement prend un peu plus de temps que d&apos;habitude, finalisation imminente...
          </span>
        </div>
      )}
    </div>
  );
}

