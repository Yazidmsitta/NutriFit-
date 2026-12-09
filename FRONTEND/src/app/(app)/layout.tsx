"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard,
  Dumbbell,
  ScanLine,
  BookOpen,
  Activity,
  User,
  ShieldAlert,
  LogOut,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { useAuth } from "@/hooks/useAuth";
import { ThemeToggle } from "@/components/ui/theme-toggle";

interface NavItem {
  label: string;
  short: string;
  href: string;
  icon: React.ComponentType<{ className?: string }>;
  badge?: string;
  adminOnly?: boolean;
}

const navItems: NavItem[] = [
  { label: "Tableau de bord", short: "Accueil", href: "/dashboard", icon: LayoutDashboard },
  { label: "Coach virtuel", short: "Coach", href: "/coach", icon: Activity, badge: "IA" },
  { label: "Analyse de repas", short: "Repas", href: "/nutrition/analyze", icon: ScanLine, badge: "IA" },
  { label: "Journal", short: "Journal", href: "/journal", icon: BookOpen },
  { label: "Salles de sport", short: "Salles", href: "/gyms", icon: Dumbbell },
  { label: "Profil", short: "Profil", href: "/profile", icon: User },
  { label: "Administration", short: "Admin", href: "/admin", icon: ShieldAlert, adminOnly: true },
];

function Logo({ compact = false }: { compact?: boolean }) {
  return (
    <Link
      href="/dashboard"
      className="flex items-center gap-2.5 rounded-xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
    >
      <span
        className={cn(
          "flex items-center justify-center rounded-[10px] bg-lime-400 font-display font-bold text-ink-900",
          compact ? "h-8 w-8 text-sm" : "h-9 w-9"
        )}
      >
        N
      </span>
      <span className={cn("font-display font-bold tracking-tight", compact ? "text-lg" : "text-xl")}>
        NutriFit
      </span>
    </Link>
  );
}

export default function AppLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { user, logout } = useAuth();
  const isAdmin = user?.role === "ADMIN";
  const visibleNavItems = navItems.filter((item) => !item.adminOnly || isAdmin);

  const isActive = (href: string) =>
    pathname === href || (href !== "/dashboard" && pathname?.startsWith(href));

  return (
    <div className="flex min-h-screen bg-background text-foreground">
      {/* Barre latérale (ordinateur) */}
      <aside
        className="fixed inset-y-0 z-40 hidden w-60 flex-col border-r border-border bg-card md:flex"
        aria-label="Barre latérale de navigation"
      >
        <div className="flex h-20 items-center px-6">
          <Logo />
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-2" aria-label="Navigation principale">
          {visibleNavItems.map((item) => {
            const Icon = item.icon;
            const active = isActive(item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "flex items-center justify-between rounded-xl px-3.5 py-2.5 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                  active
                    ? "bg-ink-900 text-white dark:bg-lime-400 dark:text-ink-900"
                    : "text-muted-foreground hover:bg-muted hover:text-foreground"
                )}
              >
                <span className="flex items-center gap-3">
                  <Icon className="h-[18px] w-[18px]" />
                  {item.label}
                </span>
                {item.badge && (
                  <span
                    className={cn(
                      "rounded-full px-2 py-0.5 text-[10px] font-bold",
                      active ? "bg-lime-400 text-ink-900 dark:bg-ink-900 dark:text-lime-400" : "bg-muted text-muted-foreground"
                    )}
                  >
                    {item.badge}
                  </span>
                )}
              </Link>
            );
          })}
        </nav>

        <div className="space-y-3 border-t border-border p-4">
          <div className="flex items-center justify-between px-1">
            <span className="text-xs font-medium text-muted-foreground">Mode sombre</span>
            <ThemeToggle />
          </div>
          <div className="flex items-center justify-between rounded-xl bg-muted p-2">
            <div className="flex items-center gap-3 overflow-hidden">
              <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-ink-900 text-sm font-bold text-lime-400 dark:bg-lime-400 dark:text-ink-900">
                {(user?.firstName?.[0] || user?.name?.[0] || "U").toUpperCase()}
              </span>
              <span className="flex flex-col truncate">
                <span className="truncate text-sm font-semibold">
                  {user ? user.firstName || user.name || "Athlète" : "Utilisateur"}
                </span>
                <span className="truncate text-xs text-muted-foreground">
                  {user?.role === "ADMIN" ? "Administrateur" : "Membre"}
                </span>
              </span>
            </div>
            <button
              onClick={() => logout()}
              type="button"
              className="rounded-lg p-2 text-muted-foreground transition-colors hover:bg-card hover:text-destructive focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              aria-label="Se déconnecter"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        </div>
      </aside>

      {/* Contenu */}
      <div className="flex min-w-0 flex-1 flex-col pb-20 md:pb-10 md:pl-60">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-border bg-card px-4 md:hidden">
          <Logo compact />
          <div className="flex items-center gap-1">
            <ThemeToggle />
            <Link
              href="/profile"
              className="ml-1 flex h-9 w-9 items-center justify-center rounded-full bg-ink-900 text-sm font-bold text-lime-400 dark:bg-lime-400 dark:text-ink-900"
              aria-label="Mon profil"
            >
              {(user?.firstName?.[0] || user?.name?.[0] || "U").toUpperCase()}
            </Link>
          </div>
        </header>
        <main className="mx-auto w-full max-w-7xl flex-1 p-4 sm:p-6 md:p-10">{children}</main>
      </div>

      {/* Barre d'onglets (mobile) */}
      <nav
        className="fixed inset-x-0 bottom-0 z-50 flex h-16 items-center justify-around border-t border-border bg-card px-1 md:hidden"
        aria-label="Navigation mobile"
      >
        {visibleNavItems.slice(0, 5).map((item) => {
          const Icon = item.icon;
          const active = isActive(item.href);
          return (
            <Link
              key={item.href}
              href={item.href}
              aria-current={active ? "page" : undefined}
              className={cn(
                "flex h-full w-full flex-col items-center justify-center gap-1 text-[11px] font-semibold focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                active ? "text-foreground" : "text-muted-foreground"
              )}
            >
              <span
                className={cn(
                  "flex h-7 w-12 items-center justify-center rounded-full",
                  active && "bg-lime-400 text-ink-900"
                )}
              >
                <Icon className="h-[18px] w-[18px]" />
              </span>
              {item.short}
            </Link>
          );
        })}
      </nav>
    </div>
  );
}
