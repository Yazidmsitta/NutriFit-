"use client";

import React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  Dumbbell,
  Play,
  VideoOff,
  Flame,
  Award,
  Sparkles,
  ShieldCheck,
} from "lucide-react";
import { PageHeader } from "@/components/ui/page-header";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { coachApiService } from "@/services/coach";
import { DEFAULT_EXERCISES } from "@/lib/coach";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";

export default function CoachSelectionPage() {
  const { data: exercises = Object.values(DEFAULT_EXERCISES), isLoading } = useQuery({
    queryKey: ["exercises"],
    queryFn: coachApiService.getExercises,
  });

  return (
    <div className="space-y-8 animate-in fade-in-50 duration-300">
      <PageHeader
        title="Coach virtuel en temps réel"
        description="Choisissez votre exercice pour démarrer l'analyse posturale assistée par vision artificielle MediaPipe."
        badge="IA Vision Active"
        badgeVariant="coach"
        action={
          <div className="flex items-center gap-2 px-3 py-1.5 rounded-full bg-coach/10 text-coach text-xs font-semibold">
            <VideoOff className="h-3.5 w-3.5" />
            <span>Placez-vous à 2m · Flux vidéo 100% privé non enregistré</span>
          </div>
        }
      />

      {/* Grid of Exercises */}
      {isLoading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <Skeleton className="h-56 rounded-2xl" />
          <Skeleton className="h-56 rounded-2xl" />
          <Skeleton className="h-56 rounded-2xl" />
          <Skeleton className="h-56 rounded-2xl" />
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 items-stretch">
          {exercises.map((ex) => (
            <Card
              key={ex.id}
              className="flex flex-col justify-between border-2 border-border hover:border-coach/70 transition-all duration-300 p-6 rounded-2xl shadow-sm hover:shadow-lg group"
              data-testid={`coach-exercise-card-${ex.id}`}
            >
              <div className="space-y-4">
                <div className="flex items-start justify-between">
                  <div className="space-y-1">
                    <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-coach/10 text-coach border border-coach/20">
                      {ex.difficulty}
                    </span>
                    <h2 className="text-2xl font-extrabold text-foreground tracking-tight group-hover:text-coach transition-colors">
                      {ex.name}
                    </h2>
                  </div>
                  <div className="h-12 w-12 rounded-xl bg-coach/10 text-coach flex items-center justify-center font-bold">
                    <Dumbbell className="h-6 w-6" />
                  </div>
                </div>

                <p className="text-xs text-muted-foreground font-medium">
                  <strong>Muscles ciblés :</strong> {ex.targetMuscles}
                </p>

                {/* Instructions preview */}
                <ul className="text-xs text-muted-foreground space-y-1 list-disc list-inside">
                  {ex.instructions.slice(0, 2).map((inst, i) => (
                    <li key={i}>{inst}</li>
                  ))}
                </ul>
              </div>

              <div className="pt-6">
                <Link href={`/coach/session/${ex.id}`} className="w-full">
                  <Button
                    variant="coach"
                    size="lg"
                    className="w-full gap-2 text-sm font-bold shadow-md"
                    data-testid={`start-session-button-${ex.id}`}
                  >
                    <Play className="h-4 w-4 fill-current" />
                    <span>Commencer la séance</span>
                  </Button>
                </Link>
              </div>
            </Card>
          ))}
        </div>
      )}

      {/* Security Banner */}
      <div className="rounded-2xl border border-border/80 bg-muted/40 p-5 flex items-center gap-3.5">
        <ShieldCheck className="h-6 w-6 text-emerald-500 shrink-0" />
        <p className="text-xs text-muted-foreground leading-relaxed">
          <strong>Confidentialité garantie :</strong> Le modèle PoseLandmarker s&apos;exécute
          exclusivement en local dans la mémoire de votre navigateur grâce au WebGL/GPU. Aucune
          image ni flux caméra n&apos;est jamais transmis ou sauvegardé sur le serveur.
        </p>
      </div>
    </div>
  );
}

