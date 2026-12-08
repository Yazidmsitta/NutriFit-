import React from "react";
import Link from "next/link";
import { Heart } from "lucide-react";

export function Footer() {
  return (
    <footer className="border-t border-border/40 py-10 bg-card/40">
      <div className="mx-auto max-w-7xl px-5 sm:px-8 grid gap-8 md:grid-cols-4">
        <div className="space-y-3 md:col-span-2">
          <div className="flex items-center gap-2">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-lime-400 font-display font-bold text-ink-900">
              N
            </span>
            <span className="font-display text-lg font-bold text-foreground">NutriFit</span>
          </div>
          <p className="text-sm text-muted-foreground max-w-sm leading-relaxed">
            La solution tout-en-un connectant intelligence artificielle, coaching posture en direct,
            nutrition intelligente et les meilleures salles de sport partenaires.
          </p>
        </div>

        <div className="space-y-3">
          <h4 className="text-sm font-semibold text-foreground">Navigation</h4>
          <ul className="space-y-2 text-sm text-muted-foreground">
            <li>
              <Link href="/gyms" className="hover:text-foreground transition-colors">
                Trouver une salle
              </Link>
            </li>
            <li>
              <Link href="/nutrition/analyze" className="hover:text-foreground transition-colors">
                Analyse de repas & Macros
              </Link>
            </li>
            <li>
              <Link href="/coach" className="hover:text-foreground transition-colors">
                Coach Virtuel IA
              </Link>
            </li>
            <li>
              <Link href="/dashboard" className="hover:text-foreground transition-colors">
                Suivi de progression
              </Link>
            </li>
          </ul>
        </div>

        <div className="space-y-3">
          <h4 className="text-sm font-semibold text-foreground">Plateforme</h4>
          <ul className="space-y-2 text-sm text-muted-foreground">
            <li>
              <Link href="/login" className="hover:text-foreground transition-colors">
                Espace Membre
              </Link>
            </li>
            <li>
              <Link href="/admin" className="hover:text-foreground transition-colors">
                Administration
              </Link>
            </li>
            <li>
              <span className="text-xs text-muted-foreground">Version 1.0.0</span>
            </li>
          </ul>
        </div>
      </div>

      <div className="container mt-8 pt-6 border-t border-border/40 flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-muted-foreground">
        <p>© {new Date().getFullYear()} NutriFit. Tous droits réservés.</p>
        <p className="flex items-center gap-1">
          Développé avec <Heart className="h-3.5 w-3.5 text-rose-500 fill-rose-500" /> pour votre santé
        </p>
      </div>
    </footer>
  );
}
