"use client";

import React from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import {
  Clock,
  CheckCircle2,
  AlertTriangle,
  RotateCcw,
  LayoutDashboard,
  History,
  Target,
  TrendingUp,
  Award,
} from "lucide-react";
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  ReferenceLine,
} from "recharts";
import { coachApiService } from "@/services/coach";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { ProgressBar } from "@/components/ui/progress-bar";

export default function CoachSummaryPage() {
  const params = useParams();
  const sessionId = (params?.sessionId as string) || "session-demo";

  const { data: summary, isLoading } = useQuery({
    queryKey: ["session-summary", sessionId],
    queryFn: () => coachApiService.getSessionSummary(sessionId),
  });

  const formatDuration = (totalSeconds: number = 0) => {
    const mins = Math.floor(totalSeconds / 60);
    const secs = totalSeconds % 60;
    return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
  };

  if (isLoading || !summary) {
    return (
      <div className="container max-w-4xl py-10 space-y-6">
        <Skeleton className="h-36 w-full rounded-2xl" />
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
          {[...Array(4)].map((_, i) => (
            <Skeleton key={i} className="h-28 rounded-xl" />
          ))}
        </div>
        <Skeleton className="h-72 w-full rounded-2xl" />
        <Skeleton className="h-48 w-full rounded-2xl" />
      </div>
    );
  }

  const maxErrorCount = Math.max(
    ...(summary.errors?.map((e) => e.count) || [1]),
    1
  );
  const isHoldExercise = summary.exerciseId === "planche";

  return (
    <div
      className="container max-w-4xl py-8 sm:py-12 space-y-8 animate-in fade-in-50 duration-300"
      data-testid="summary-page"
    >
      {/* ── Header Banner ── */}
      <div
        className="rounded-3xl brand-gradient text-white p-6 sm:p-8 shadow-xl flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4"
        data-testid="summary-banner"
      >
        <div className="space-y-1">
          <span className="text-xs uppercase tracking-wider font-bold opacity-80">
            Séance terminée · {summary.date}
          </span>
          <h1 className="text-3xl sm:text-4xl font-extrabold tracking-tight">
            Bravo ! {summary.exerciseName}
          </h1>
          <p className="text-xs sm:text-sm opacity-90">
            Vos répétitions et postures ont été analysées avec succès.
          </p>
        </div>
        <div className="px-5 py-2.5 rounded-full bg-white/20 backdrop-blur-md font-extrabold text-xl sm:text-2xl tabular-nums shadow-sm">
          {summary.accuracyScore}% réussite
        </div>
      </div>

      {/* ── KPI Cards ── */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <Card className="p-5 rounded-2xl shadow-sm" data-testid="kpi-duration">
          <div className="flex items-center justify-between mb-2">
            <p className="text-xs text-muted-foreground font-semibold">
              Durée totale
            </p>
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-purple-50 text-purple-600 dark:bg-purple-950/40 dark:text-purple-400">
              <Clock className="h-4 w-4" aria-hidden="true" />
            </div>
          </div>
          <p className="text-2xl font-extrabold text-foreground tabular-nums">
            {formatDuration(summary.duration)}
          </p>
        </Card>

        <Card
          className="p-5 rounded-2xl shadow-sm"
          data-testid="kpi-total-reps"
        >
          <div className="flex items-center justify-between mb-2">
            <p className="text-xs text-muted-foreground font-semibold">
              Répétitions totales
            </p>
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-50 text-blue-600 dark:bg-blue-950/40 dark:text-blue-400">
              <Target className="h-4 w-4" aria-hidden="true" />
            </div>
          </div>
          <p className="text-2xl font-extrabold text-foreground tabular-nums">
            {isHoldExercise ? `${summary.duration}s` : summary.totalReps}
          </p>
        </Card>

        <Card
          className="p-5 rounded-2xl shadow-sm"
          data-testid="kpi-valid-reps"
        >
          <div className="flex items-center justify-between mb-2">
            <p className="text-xs text-muted-foreground font-semibold">
              Répétitions valides
            </p>
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-50 text-emerald-600 dark:bg-emerald-950/40 dark:text-emerald-400">
              <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
            </div>
          </div>
          <p className="text-2xl font-extrabold text-emerald-600 dark:text-emerald-400 tabular-nums">
            {isHoldExercise ? "—" : summary.validReps}
          </p>
        </Card>

        <Card className="p-5 rounded-2xl shadow-sm" data-testid="kpi-accuracy">
          <div className="flex items-center justify-between mb-2">
            <p className="text-xs text-muted-foreground font-semibold">
              Taux de réussite
            </p>
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-purple-50 text-purple-600 dark:bg-purple-950/40 dark:text-purple-400">
              <Award className="h-4 w-4" aria-hidden="true" />
            </div>
          </div>
          <p className="text-2xl font-extrabold text-purple-600 dark:text-purple-400 tabular-nums">
            {summary.accuracyScore}%
          </p>
        </Card>
      </div>

      {/* ── Performance Chart ── */}
      <Card className="rounded-2xl shadow-sm p-6" data-testid="chart-container">
        <h2 className="text-base font-bold text-foreground flex items-center gap-2 mb-4">
          <TrendingUp className="h-5 w-5 text-purple-600 dark:text-purple-400" />
          <span>Qualité par répétition</span>
        </h2>

        {isHoldExercise || !summary.repData || summary.repData.length === 0 ? (
          <div className="flex items-center justify-center h-48 text-sm text-muted-foreground">
            {isHoldExercise
              ? "Exercice de maintien — pas de données par répétition"
              : "Aucune donnée de répétition disponible"}
          </div>
        ) : (
          <ResponsiveContainer width="100%" height={280}>
            <AreaChart
              data={summary.repData}
              margin={{ top: 10, right: 10, left: -20, bottom: 0 }}
            >
              <defs>
                <linearGradient
                  id="qualityGradient"
                  x1="0"
                  y1="0"
                  x2="0"
                  y2="1"
                >
                  <stop
                    offset="5%"
                    stopColor="hsl(262, 83%, 50%)"
                    stopOpacity={0.3}
                  />
                  <stop
                    offset="95%"
                    stopColor="hsl(262, 83%, 50%)"
                    stopOpacity={0}
                  />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" className="stroke-border" />
              <XAxis
                dataKey="rep"
                tick={{ fontSize: 12 }}
                className="fill-muted-foreground"
              />
              <YAxis
                domain={[0, 100]}
                tick={{ fontSize: 12 }}
                className="fill-muted-foreground"
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: "hsl(var(--card))",
                  borderColor: "hsl(var(--border))",
                  borderRadius: "0.75rem",
                  fontSize: "0.8rem",
                }}
                formatter={(value: number) => [`${value}%`, "Qualité"]}
                labelFormatter={(label) => `Rép. ${label}`}
              />
              <ReferenceLine
                y={80}
                stroke="hsl(142, 76%, 36%)"
                strokeDasharray="6 4"
                label={{
                  value: "Seuil 80%",
                  position: "insideTopRight",
                  fill: "hsl(142, 76%, 36%)",
                  fontSize: 11,
                }}
              />
              <Area
                type="monotone"
                dataKey="quality"
                stroke="hsl(262, 83%, 50%)"
                strokeWidth={2.5}
                fill="url(#qualityGradient)"
                dot={{ r: 3, fill: "hsl(262, 83%, 50%)" }}
                activeDot={{ r: 5 }}
              />
            </AreaChart>
          </ResponsiveContainer>
        )}
      </Card>

      {/* ── Errors & Corrective Tips ── */}
      <Card
        className="rounded-2xl shadow-sm p-6 space-y-4"
        data-testid="errors-section"
      >
        <h2 className="text-base font-bold text-foreground flex items-center gap-2">
          <AlertTriangle className="h-5 w-5 text-amber-500" />
          <span>Points d&apos;amélioration posturale</span>
        </h2>

        {summary.errors && summary.errors.length > 0 ? (
          <div className="space-y-3">
            {summary.errors.map((err, idx) => (
              <div
                key={idx}
                className="p-4 rounded-xl bg-amber-500/10 border border-amber-500/20 space-y-2"
              >
                <div className="flex items-start justify-between gap-4">
                  <div className="space-y-1 flex-1">
                    <p className="text-sm font-bold text-foreground">
                      {err.message}
                    </p>
                    <p className="text-xs text-muted-foreground leading-relaxed">
                      💡 {err.tip}
                    </p>
                  </div>
                  <span className="px-2.5 py-1 rounded-full bg-amber-500 text-white text-xs font-bold shrink-0">
                    {err.count} fois
                  </span>
                </div>
                <ProgressBar
                  value={err.count}
                  max={maxErrorCount}
                  showValue={false}
                  variant="default"
                  size="sm"
                />
              </div>
            ))}
          </div>
        ) : (
          <div className="flex items-center gap-3 p-4 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-emerald-600 dark:text-emerald-400 text-sm font-semibold">
            <CheckCircle2 className="h-5 w-5 shrink-0" />
            <span>
              Aucune erreur détectée — votre exécution était exemplaire !
            </span>
          </div>
        )}
      </Card>

      {/* ── Navigation Buttons ── */}
      <div className="flex flex-wrap items-center justify-end gap-3 pt-4">
        <Link href={`/coach/session/${summary.exerciseId}`}>
          <Button
            variant="outline"
            size="lg"
            className="gap-2 text-xs font-bold"
            data-testid="btn-refaire"
          >
            <RotateCcw className="h-4 w-4" />
            <span>Refaire la séance</span>
          </Button>
        </Link>

        <Link href="/coach/history">
          <Button
            variant="outline"
            size="lg"
            className="gap-2 text-xs font-bold"
            data-testid="btn-historique"
          >
            <History className="h-4 w-4" />
            <span>Historique</span>
          </Button>
        </Link>

        <Link href="/dashboard">
          <Button
            size="lg"
            className="gap-2 text-xs font-bold bg-purple-600 hover:bg-purple-700 text-white shadow-md"
            data-testid="btn-dashboard"
          >
            <LayoutDashboard className="h-4 w-4" />
            <span>Tableau de bord</span>
          </Button>
        </Link>
      </div>
    </div>
  );
}
