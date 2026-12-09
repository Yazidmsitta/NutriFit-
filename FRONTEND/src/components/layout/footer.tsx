import React from "react";
import Link from "next/link";

const columns = [
  {
    title: "Fonctionnalités",
    links: [
      { href: "/coach", label: "Coach virtuel" },
      { href: "/nutrition/analyze", label: "Analyse de repas" },
      { href: "/journal", label: "Journal alimentaire" },
      { href: "/gyms", label: "Salles de sport" },
    ],
  },
  {
    title: "Compte",
    links: [
      { href: "/register", label: "Créer un compte" },
      { href: "/login", label: "Se connecter" },
      { href: "/dashboard", label: "Tableau de bord" },
    ],
  },
];

export function Footer() {
  return (
    <footer className="border-t border-border bg-card/60">
      <div className="mx-auto grid max-w-7xl gap-10 px-5 py-12 sm:px-8 md:grid-cols-[2fr_1fr_1fr]">
        <div className="space-y-4">
          <Link href="/" className="flex w-fit items-center gap-2.5" aria-label="NutriFit, accueil">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-lime-400 font-display text-lg font-bold text-ink-900">
              N
            </span>
            <span className="font-display text-lg font-bold text-foreground">NutriFit</span>
          </Link>
          <p className="max-w-sm text-sm leading-relaxed text-muted-foreground">
            Un coach qui compte vos répétitions devant la caméra, une analyse de repas à partir d&apos;une photo, et un
            journal qui relie entraînement et nutrition.
          </p>
        </div>

        {columns.map((col) => (
          <div key={col.title} className="space-y-3">
            <h4 className="text-sm font-semibold text-foreground">{col.title}</h4>
            <ul className="space-y-2 text-sm text-muted-foreground">
              {col.links.map((l) => (
                <li key={l.href}>
                  <Link href={l.href} className="transition-colors hover:text-foreground">
                    {l.label}
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>

      <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-2 border-t border-border px-5 py-6 text-xs text-muted-foreground sm:flex-row sm:px-8">
        <p>© {new Date().getFullYear()} NutriFit · Projet de fin d&apos;études</p>
        <p>Analyse des images effectuée en local, sur votre ordinateur.</p>
      </div>
    </footer>
  );
}
