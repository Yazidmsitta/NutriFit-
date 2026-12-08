"use client";

import * as React from "react";
import Link from "next/link";
import { ArrowLeft, Trash2, Activity } from "lucide-react";
import { PageHeader } from "@/components/ui/page-header";
import { exerciseName } from "@/services/fitmotion";
import { CoachSessionRecord, deleteCoachSession, loadCoachSessions } from "@/services/coach-history";

function formatDuration(seconds: number) {
  const m = Math.floor(seconds / 60);
  const s = seconds % 60;
  return m ? `${m} min ${String(s).padStart(2, "0")} s` : `${s} s`;
}

export default function CoachHistoryPage() {
  const [sessions, setSessions] = React.useState<CoachSessionRecord[] | null>(null);

  React.useEffect(() => setSessions(loadCoachSessions()), []);

  const totalReps = sessions?.reduce((sum, s) => sum + s.totalReps, 0) ?? 0;
  const totalMinutes = Math.round((sessions?.reduce((sum, s) => sum + s.durationSeconds, 0) ?? 0) / 60);

  return (
    <div className="flex flex-col gap-6">
      <Link href="/coach" className="inline-flex w-fit items-center gap-2 text-sm font-semibold text-muted-foreground hover:text-foreground">
        <ArrowLeft className="h-4 w-4" />
        Retour au coach
      </Link>
      <PageHeader title="Historique des séances" description="Vos séances avec le coach virtuel, enregistrées sur cet ordinateur." />

      <div className="grid gap-4 sm:grid-cols-3">
        <Stat label="Séances" value={sessions?.length ?? 0} />
        <Stat label="Répétitions" value={totalReps} />
        <Stat label="Minutes d'entraînement" value={totalMinutes} />
      </div>

      {sessions && sessions.length === 0 ? (
        <div className="flex flex-col items-center gap-4 rounded-3xl border border-dashed border-border bg-card p-12 text-center">
          <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-lime-400 text-ink-900">
            <Activity className="h-7 w-7" />
          </span>
          <div>
            <h2 className="font-display text-xl font-bold">Aucune séance pour l&apos;instant</h2>
            <p className="mt-1 text-sm text-muted-foreground">Lancez votre première séance : vos résultats apparaîtront ici.</p>
          </div>
          <Link href="/coach" className="inline-flex h-11 items-center rounded-full bg-ink-900 px-5 text-sm font-semibold text-white hover:bg-ink-700">
            Démarrer une séance
          </Link>
        </div>
      ) : (
        <ul className="flex flex-col gap-3">
          {sessions?.map((session) => (
            <li key={session.id} className="flex flex-col gap-4 rounded-2xl border border-border bg-card p-5 sm:flex-row sm:items-center">
              <div className="min-w-[180px]">
                <p className="font-semibold">
                  {new Date(session.date).toLocaleDateString("fr-FR", { weekday: "long", day: "numeric", month: "long" })}
                </p>
                <p className="text-sm text-muted-foreground">
                  {new Date(session.date).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" })} ·{" "}
                  {formatDuration(session.durationSeconds)} · {session.mode === "auto" ? "automatique" : "manuel"}
                </p>
              </div>
              <div className="flex flex-1 flex-wrap gap-2">
                {Object.entries(session.exercises)
                  .filter(([, reps]) => reps > 0)
                  .map(([id, reps]) => (
                    <span key={id} className="rounded-full bg-muted px-3 py-1.5 text-sm">
                      {exerciseName(id)} · <b>{reps}</b>
                    </span>
                  ))}
              </div>
              <div className="flex items-center gap-4">
                <div className="text-right">
                  <p className="font-display text-2xl font-bold tabular-nums">{session.totalReps}</p>
                  <p className="text-xs text-muted-foreground">
                    {session.postureScore !== null ? `posture ${session.postureScore} %` : "répétitions"}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    deleteCoachSession(session.id);
                    setSessions(loadCoachSessions());
                  }}
                  className="rounded-full p-2 text-muted-foreground hover:bg-muted hover:text-destructive"
                  aria-label="Supprimer cette séance"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-2xl border border-border bg-card p-5">
      <p className="text-sm text-muted-foreground">{label}</p>
      <p className="mt-1 font-display text-4xl font-bold tabular-nums">{value}</p>
    </div>
  );
}
