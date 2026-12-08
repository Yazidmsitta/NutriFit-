import React from "react";
import Link from "next/link";
import { ThemeToggle } from "@/components/ui/theme-toggle";

const links = [
  { href: "/coach", label: "Coach virtuel" },
  { href: "/nutrition/analyze", label: "Analyse de repas" },
  { href: "/gyms", label: "Salles de sport" },
];

export function Navbar() {
  return (
    <header className="sticky top-0 z-50 w-full border-b border-border bg-background/90 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-5 sm:px-8">
        <div className="flex items-center gap-8">
          <Link href="/" className="flex items-center gap-2.5" aria-label="NutriFit, accueil">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-lime-400 font-display text-lg font-bold text-ink-900">
              N
            </span>
            <span className="font-display text-lg font-bold">NutriFit</span>
          </Link>
          <nav className="hidden items-center gap-1 text-sm font-medium md:flex" aria-label="Navigation principale">
            {links.map((l) => (
              <Link
                key={l.href}
                href={l.href}
                className="whitespace-nowrap rounded-full px-3 py-2 text-muted-foreground hover:bg-muted hover:text-foreground"
              >
                {l.label}
              </Link>
            ))}
          </nav>
        </div>
        <div className="flex items-center gap-2">
          <ThemeToggle />
          <Link href="/login" className="hidden h-10 items-center rounded-full px-4 text-sm font-semibold hover:bg-muted sm:inline-flex">
            Se connecter
          </Link>
          <Link
            href="/register"
            className="inline-flex h-10 items-center whitespace-nowrap rounded-full bg-ink-900 px-5 text-sm font-semibold text-white hover:bg-ink-700 dark:bg-lime-400 dark:text-ink-900"
          >
            Créer un compte
          </Link>
        </div>
      </div>
    </header>
  );
}
