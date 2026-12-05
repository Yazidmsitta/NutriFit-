import React from "react";
import Link from "next/link";
import { Dumbbell, Utensils, Activity, LayoutDashboard, User, Sparkles, ArrowRight } from "lucide-react";
import { ThemeToggle } from "@/components/ui/theme-toggle";

export function Navbar() {
  return (
    <header className="sticky top-0 z-50 w-full border-b border-border/50 bg-background/80 backdrop-blur-xl supports-[backdrop-filter]:bg-background/70 shadow-[0_2px_12px_-4px_rgba(0,0,0,0.03)]">
      <div className="container flex h-16 items-center justify-between">
        <div className="flex items-center gap-6 md:gap-10">
          <Link
            href="/"
            className="flex items-center space-x-2.5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring rounded-xl p-1 transition-transform hover:scale-[1.02]"
            aria-label="Smart NutriFit Accueil"
          >
            <div className="flex h-9 w-9 items-center justify-center rounded-xl brand-gradient text-white shadow-md shadow-emerald-500/20">
              <Sparkles className="h-5 w-5" />
            </div>
            <span className="font-extrabold inline-block text-lg brand-gradient-text tracking-tight">
              Smart NutriFit
            </span>
          </Link>

          <nav className="hidden md:flex items-center gap-1 text-sm font-semibold" aria-label="Navigation principale">
            <Link
              href="/gyms"
              className="flex items-center gap-1.5 text-muted-foreground hover:text-blue-500 hover:bg-blue-500/10 transition-colors focus-visible:ring-2 focus-visible:ring-ring rounded-lg px-3 py-1.5"
            >
              <Dumbbell className="h-4 w-4" />
              Salles de sport
            </Link>
            <Link
              href="/nutrition"
              className="flex items-center gap-1.5 text-muted-foreground hover:text-emerald-500 hover:bg-emerald-500/10 transition-colors focus-visible:ring-2 focus-visible:ring-ring rounded-lg px-3 py-1.5"
            >
              <Utensils className="h-4 w-4" />
              Nutrition & Repas
            </Link>
            <Link
              href="/coach"
              className="flex items-center gap-1.5 text-muted-foreground hover:text-purple-500 hover:bg-purple-500/10 transition-colors focus-visible:ring-2 focus-visible:ring-ring rounded-lg px-3 py-1.5"
            >
              <Activity className="h-4 w-4" />
              Coach Virtuel
            </Link>
            <Link
              href="/dashboard"
              className="flex items-center gap-1.5 text-muted-foreground hover:text-foreground hover:bg-muted/70 transition-colors focus-visible:ring-2 focus-visible:ring-ring rounded-lg px-3 py-1.5"
            >
              <LayoutDashboard className="h-4 w-4" />
              Tableau de bord
            </Link>
          </nav>
        </div>

        <div className="flex items-center gap-3">
          <ThemeToggle />
          <Link
            href="/login"
            className="flex items-center gap-1.5 text-sm font-semibold px-4 py-2 rounded-xl border border-border/80 bg-card/60 hover:bg-muted transition-colors focus-visible:ring-2 focus-visible:ring-ring shadow-sm"
          >
            <User className="h-4 w-4" />
            <span>Connexion</span>
          </Link>
          <Link
            href="/register"
            className="hidden sm:inline-flex items-center gap-1.5 text-sm font-bold px-4 py-2 rounded-xl brand-gradient text-white shadow-md shadow-emerald-500/20 hover:opacity-95 hover:shadow-lg transition-all focus-visible:ring-2 focus-visible:ring-ring"
          >
            <span>S&apos;inscrire</span>
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      </div>
    </header>
  );
}
