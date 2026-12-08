"use client";

import React from "react";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { CoachSessionView } from "@/components/features/coach/coach-session-view";
import { coachApiService } from "@/services/coach";
import { ExerciseType, DEFAULT_EXERCISES } from "@/lib/coach";
import { Skeleton } from "@/components/ui/skeleton";

export default function SessionLivePage() {
  const params = useParams();
  const exerciseId = (params?.exerciseId as ExerciseType) || "squat";

  const { data: exercise = DEFAULT_EXERCISES[exerciseId] || DEFAULT_EXERCISES.squat } = useQuery({
    queryKey: ["exercise", exerciseId],
    queryFn: () => coachApiService.getExerciseById(exerciseId),
  });

  return <CoachSessionView exercise={exercise} />;
}

