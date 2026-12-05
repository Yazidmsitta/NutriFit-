"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import {
  History,
  Clock,
  Target,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Dumbbell,
  ArrowLeft,
  Calendar,
  Eye,
} from "lucide-react";
import { coachApiService } from "@/services/coach";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/empty-state";
import { ProgressBar } from "@/components/ui/progress-bar";

const CATEGORY_COLORS: Record<string, string> = {
  Musculation: "bg-blue-500",
  Gainage: "bg-purple-500",
  Cardio: "bg-orange-500",
};

export default function CoachHistoryPage() {
  const [page, setPage] = useState(0);

  const { data, isLoading } = useQuery({
    queryKey: ["session-history", page],
    queryFn: () => coachApiService.getSessionHistory(page, 10),
  });

  const formatDuration = (totalSeconds: number) => {
    const mins = Math.floor(totalSeconds / 60);
    const secs = totalSeconds % 60;
    return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
  };

  const bestScore = data?.content?.length
    ? Math.max(...data.content.map((s) => s.accuracyScore))
    : 0;

  return (
    <div className="container max-w-4xl py-8 sm:py-12 space-y-8 animate-in fade-in-50 duration-300">
      {/* ── Header ── */}
      <div className="space-y-1">
        <Link
          href="/coach"
          className="inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground transition-colors mb-2"
        >
          <ArrowLeft className="h-4 w-4" />
          <span>Retour au coach</span>
        </Link>
        <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-foreground flex items-center gap-3">
          <History className="h-7 w-7 text-purple-600 dark:text-purple-400" />
          Historique des séances
        </h1>
        <p className="text-sm text-muted-foreground">
          Retrouvez toutes vos séances d&apos;entraînement passées
        </p>
      </div>

      {/* ── Summary Stats ── */}
      {data && data.content.length > 0 && (
        <div className="grid grid-cols-3 gap-3">
          <Card className="p-4 rounded-xl text-center">
            <p className="text-xs text-muted-foreground font-medium">
              Total séances
            </p>
            <p className="text-xl font-extrabold text-foreground tabular-nums mt-1">
              {data.totalElements}
            </p>
          </Card>
          <Card className="p-4 rounded-xl text-center">
            <p className="text-xs text-muted-foreground font-medium">
              Meilleur score
            </p>
            <p className="text-xl font-extrabold text-purple-600 dark:text-purple-400 tabular-nums mt-1">
              {bestScore}%
            </p>
          </Card>
          <Card className="p-4 rounded-xl text-center">
            <p className="text-xs text-muted-foreground font-medium">
              Dernière séance
            </p>
            <p className="text-sm font-extrabold text-foreground mt-1">
              {data.content[0]?.date || "—"}
            </p>
          </Card>
        </div>
      )}

      {/* ── Loading ── */}
      {isLoading && (
        <div className="space-y-4">
          {[...Array(5)].map((_, i) => (
            <Skeleton key={i} className="h-28 rounded-2xl" />
          ))}
        </div>
      )}

      {/* ── Empty State ── */}
      {!isLoading && (!data || data.content.length === 0) && (
        <EmptyState
          icon={Dumbbell}
          title="Aucune séance enregistrée"
          description="Commencez votre première séance d'entraînement avec le coach virtuel !"
          action={{
            label: "Commencer une séance",
            href: "/coach",
          }}
        />
      )}

      {/* ── Session List ── */}
      {!isLoading && data && data.content.length > 0 && (
        <div className="space-y-3" data-testid="history-list">
          {data.content.map((session) => (
            <Link
              key={session.id}
              href={`/coach/summary/${session.id}`}
              className="block group"
            >
              <Card
                className="p-5 rounded-2xl shadow-sm hover:shadow-md transition-all hover:border-purple-300 dark:hover:border-purple-700 cursor-pointer"
                data-testid={`session-card-${session.id}`}
              >
                <div className="flex items-center gap-4">
                  {/* Category Dot */}
                  <div
                    className={`h-3 w-3 rounded-full shrink-0 ${
                      CATEGORY_COLORS[session.exerciseCategory] || "bg-gray-400"
                    }`}
                    aria-hidden="true"
                  />

                  {/* Main Info */}
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      <h3 className="text-sm font-bold text-foreground">
                        {session.exerciseName}
                      </h3>
                      <span className="px-2 py-0.5 rounded-full bg-muted text-muted-foreground text-[10px] font-semibold uppercase tracking-wide">
                        {session.exerciseCategory}
                      </span>
                    </div>

                    <div className="flex items-center gap-4 mt-1.5 text-xs text-muted-foreground flex-wrap">
                      <span className="inline-flex items-center gap-1">
                        <Calendar className="h-3 w-3" /> {session.date}
                      </span>
                      <span className="inline-flex items-center gap-1">
                        <Clock className="h-3 w-3" />{" "}
                        {formatDuration(session.duration)}
                      </span>
                      <span className="inline-flex items-center gap-1">
                        <Target className="h-3 w-3" /> {session.totalReps} reps
                      </span>
                      <span className="inline-flex items-center gap-1">
                        <CheckCircle2 className="h-3 w-3 text-emerald-500" />{" "}
                        {session.validReps} valides
                      </span>
                    </div>

                    {/* Accuracy Bar */}
                    <div className="mt-2 flex items-center gap-3">
                      <ProgressBar
                        value={session.accuracyScore}
                        showValue={false}
                        size="sm"
                        variant={
                          session.accuracyScore >= 90
                            ? "nutrition"
                            : session.accuracyScore >= 70
                            ? "default"
                            : "default"
                        }
                        className="flex-1"
                      />
                      <span
                        className={`text-xs font-bold tabular-nums ${
                          session.accuracyScore >= 90
                            ? "text-emerald-600 dark:text-emerald-400"
                            : session.accuracyScore >= 70
                            ? "text-amber-600 dark:text-amber-400"
                            : "text-red-600 dark:text-red-400"
                        }`}
                      >
                        {session.accuracyScore}%
                      </span>
                    </div>
                  </div>

                  {/* Arrow */}
                  <Eye className="h-4 w-4 text-muted-foreground opacity-0 group-hover:opacity-100 transition-opacity shrink-0" />
                </div>
              </Card>
            </Link>
          ))}
        </div>
      )}

      {/* ── Pagination ── */}
      {data && data.totalPages > 1 && (
        <div
          className="flex items-center justify-center gap-4 pt-4"
          data-testid="pagination"
        >
          <Button
            variant="outline"
            size="sm"
            onClick={() => setPage((p) => Math.max(0, p - 1))}
            disabled={page === 0}
            className="gap-1.5"
            data-testid="btn-previous"
          >
            <ChevronLeft className="h-4 w-4" />
            Précédent
          </Button>

          <span className="text-sm text-muted-foreground font-medium tabular-nums">
            Page {page + 1} sur {data.totalPages}
          </span>

          <Button
            variant="outline"
            size="sm"
            onClick={() =>
              setPage((p) => Math.min(data.totalPages - 1, p + 1))
            }
            disabled={page >= data.totalPages - 1}
            className="gap-1.5"
            data-testid="btn-next"
          >
            Suivant
            <ChevronRight className="h-4 w-4" />
          </Button>
        </div>
      )}
    </div>
  );
}

