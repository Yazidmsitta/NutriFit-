import React from "react";
import { Activity, NotebookPen, ScanLine } from "lucide-react";

const points = [
  { icon: Activity, title: "Coach virtuel", text: "Exercice reconnu et répétitions comptées devant la caméra." },
  { icon: ScanLine, title: "Analyse de repas", text: "Aliments, poids et macros estimés à partir d'une photo." },
  { icon: NotebookPen, title: "Journal", text: "Nutrition et entraînement réunis dans un seul suivi." },
];

/** Gabarit des pages de connexion et d'inscription : panneau de marque + formulaire. */
export function AuthShell({
  title,
  subtitle,
  children,
}: {
  title: string;
  subtitle: string;
  children: React.ReactNode;
}) {
  return (
    <div className="mx-auto grid w-full max-w-6xl gap-6 px-4 py-8 sm:px-8 sm:py-12 lg:grid-cols-2 lg:items-stretch">
      <aside className="surface-ink hidden flex-col justify-between rounded-[2rem] p-10 lg:flex">
        <div>
          <span className="w-fit rounded-full bg-lime-400 px-3 py-1 text-xs font-semibold text-ink-900">NutriFit</span>
          <h2 className="mt-6 font-display text-4xl font-bold leading-tight tracking-tight">
            Bougez mieux.
            <br />
            Mangez juste.
          </h2>
          <p className="mt-3 max-w-sm text-sm text-ink-300">
            Tout votre suivi sport et nutrition, piloté par des modèles de vision qui tournent sur votre ordinateur.
          </p>
        </div>
        <ul className="mt-10 space-y-5">
          {points.map(({ icon: Icon, title, text }) => (
            <li key={title} className="flex gap-4">
              <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-white/10 text-lime-400">
                <Icon className="h-5 w-5" />
              </span>
              <div>
                <p className="text-sm font-semibold">{title}</p>
                <p className="text-sm text-ink-300">{text}</p>
              </div>
            </li>
          ))}
        </ul>
      </aside>

      <section className="flex flex-col justify-center rounded-[2rem] border border-border bg-card p-6 shadow-sm sm:p-10">
        <div className="mb-8">
          <h1 className="font-display text-3xl font-bold tracking-tight">{title}</h1>
          <p className="mt-2 text-sm text-muted-foreground">{subtitle}</p>
        </div>
        {children}
      </section>
    </div>
  );
}
