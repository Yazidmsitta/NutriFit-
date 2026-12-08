"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard,
  Dumbbell,
  Utensils,
  BookOpen,
  Activity,
  User,
  ShieldAlert,
  LogOut,
  Sparkles,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { useAuth } from "@/hooks/useAuth";
import { ThemeToggle } from "@/components/ui/theme-toggle";

interface NavItem {
  label: string;
  href: string;
  icon: React.ComponentType<{ className?: string }>;
  accentColor?: string;
  badge?: string;
  adminOnly?: boolean;
}

const navItems: NavItem[] = [
  {
    label: "Tableau de bord",
    href: "/dashboard",
    icon: LayoutDashboard,
  },
  {
    label: "Salles",
    href: "/gyms",
    icon: Dumbbell,
    accentColor: "group-hover:text-blue-500 text-blue-500",
  },
  {
    label: "Analyse repas",
    href: "/nutrition/scan",
    icon: Utensils,
    accentColor: "group-hover:text-emerald-500 text-emerald-500",
    badge: "IA",
  },
  {
    label: "Journal",
    href: "/nutrition/journal",
    icon: BookOpen,
  },
  {
    label: "Coach virtuel",
    href: "/coach",
    icon: Activity,
    accentColor: "group-hover:text-purple-500 text-purple-500",
    badge: "Live",
  },
  {
    label: "Profil",
    href: "/profile",
    icon: User,
  },
  {
    label: "Administration",
    href: "/admin",
    icon: ShieldAlert,
    adminOnly: true,
  },
];

export default function AppLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { user, logout } = useAuth();
  const isAdmin = user?.role === "ADMIN";

  // Filter items based on user role
  const visibleNavItems = navItems.filter((item) => !item.adminOnly || isAdmin);

  return (
    <div className="flex min-h-screen bg-background mesh-gradient-bg text-foreground">
      {/* ======================================================== */}
      {/* 1. DESKTOP SIDEBAR (Left - Hidden on mobile)             */}
      {/* ======================================================== */}
      <aside
        className="hidden md:flex flex-col w-64 border-r border-border/60 bg-card/75 backdrop-blur-xl fixed inset-y-0 z-40 shadow-[4px_0_24px_-4px_rgba(0,0,0,0.02)]"
        aria-label="Barre latérale de navigation"
      >
        {/* Brand Header */}
        <div className="h-20 flex items-center px-6 border-b border-border/50 gap-3">
          <Link
            href="/dashboard"
            className="flex items-center gap-3 focus-visible:ring-2 focus-visible:ring-ring rounded-xl p-1 transition-transform hover:scale-[1.02]"
          >
            <div className="flex h-10 w-10 items-center justify-center rounded-2xl brand-gradient text-white shadow-md shadow-emerald-500/20">
              <Sparkles className="h-5 w-5" />
            </div>
            <div className="flex flex-col">
              <span className="font-extrabold text-lg brand-gradient-text leading-none tracking-tight">
                Smart NutriFit
              </span>
              <span className="text-[10px] font-semibold text-muted-foreground uppercase tracking-widest mt-1">
                Plateforme Santé & IA
              </span>
            </div>
          </Link>
        </div>

        {/* Navigation Links */}
        <nav className="flex-1 px-3 py-6 space-y-1.5 overflow-y-auto">
          {visibleNavItems.map((item) => {
            const Icon = item.icon;
            const isActive =
              pathname === item.href ||
              (item.href !== "/dashboard" && pathname?.startsWith(item.href));

            return (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "relative flex items-center justify-between px-3.5 py-2.5 rounded-xl text-sm font-semibold transition-all duration-200 group focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                  isActive
                    ? "bg-gradient-to-r from-emerald-500/15 via-blue-500/10 to-transparent text-primary shadow-sm border-l-4 border-emerald-500"
                    : "text-muted-foreground hover:bg-muted/70 hover:text-foreground hover:translate-x-0.5"
                )}
                aria-current={isActive ? "page" : undefined}
              >
                <div className="flex items-center gap-3">
                  <Icon
                    className={cn(
                      "h-5 w-5 transition-transform duration-200 group-hover:scale-110",
                      isActive
                        ? "text-primary"
                        : cn("text-muted-foreground", item.accentColor)
                    )}
                  />
                  <span>{item.label}</span>
                </div>

                {item.badge && (
                  <span
                    className={cn(
                      "text-[10px] font-bold px-2 py-0.5 rounded-full uppercase tracking-wider",
                      isActive
                        ? "bg-primary text-primary-foreground"
                        : "bg-muted text-muted-foreground group-hover:bg-primary/10 group-hover:text-primary transition-colors"
                    )}
                  >
                    {item.badge}
                  </span>
                )}
              </Link>
            );
          })}
        </nav>

        {/* User Profile & Theme toggle at bottom */}
        <div className="p-4 border-t border-border/50 space-y-3 bg-muted/20">
          <div className="flex items-center justify-between px-2">
            <span className="text-xs text-muted-foreground font-semibold">Mode sombre</span>
            <ThemeToggle />
          </div>

          <div className="flex items-center justify-between p-2 rounded-xl bg-card border border-border/60 shadow-sm">
            <div className="flex items-center gap-3 overflow-hidden">
              <div className="relative">
                <div className="h-9 w-9 rounded-full brand-gradient text-white flex items-center justify-center font-extrabold text-sm shadow-sm shrink-0">
                  {(user?.firstName?.[0] || user?.name?.[0] || "U").toUpperCase()}
                </div>
                <div className="absolute -bottom-0.5 -right-0.5 h-3 w-3 rounded-full bg-emerald-500 border-2 border-card" />
              </div>
              <div className="flex flex-col truncate">
                <span className="text-xs font-bold truncate text-foreground">
                  {user ? `${user.firstName || user.name || "Athlète"}` : "Utilisateur"}
                </span>
                <span className="text-[10px] font-medium text-muted-foreground truncate uppercase tracking-wider">
                  {user?.role || "MEMBRE"}
                </span>
              </div>
            </div>

            <button
              onClick={() => logout()}
              type="button"
              className="p-2 text-muted-foreground hover:text-destructive hover:bg-destructive/10 transition-colors rounded-lg focus-visible:ring-2 focus-visible:ring-ring"
              title="Déconnexion"
              aria-label="Se déconnecter"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        </div>
      </aside>

      {/* ======================================================== */}
      {/* 2. MAIN CONTENT AREA (Offset by sidebar width on desktop)*/}
      {/* ======================================================== */}
      <div className="flex-1 flex flex-col md:pl-64 min-w-0 pb-20 md:pb-8">
        {/* Mobile Header */}
        <header className="md:hidden flex h-16 items-center justify-between px-4 border-b border-border/60 bg-card/80 backdrop-blur-xl sticky top-0 z-30 shadow-sm">
          <Link href="/dashboard" className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-xl brand-gradient text-white shadow-sm">
              <Sparkles className="h-4 w-4" />
            </div>
            <span className="font-extrabold text-base brand-gradient-text">Smart NutriFit</span>
          </Link>
          <ThemeToggle />
        </header>

        {/* Page Inner Content */}
        <main className="flex-1 p-4 sm:p-6 md:p-8 max-w-7xl w-full mx-auto animate-in fade-in-50 duration-200">
          {children}
        </main>
      </div>

      {/* ======================================================== */}
      {/* 3. MOBILE BOTTOM TAB BAR (Hidden on desktop)             */}
      {/* ======================================================== */}
      <nav
        className="md:hidden fixed bottom-0 inset-x-0 z-50 h-16 border-t border-border/60 bg-card/90 backdrop-blur-xl flex items-center justify-around px-2 shadow-xl"
        aria-label="Navigation mobile principale"
      >
        {visibleNavItems.slice(0, 5).map((item) => {
          const Icon = item.icon;
          const isActive =
            pathname === item.href ||
            (item.href !== "/dashboard" && pathname?.startsWith(item.href));

          return (
            <Link
              key={item.href}
              href={item.href}
              className={cn(
                "relative flex flex-col items-center justify-center w-full h-full py-1 text-[10px] font-bold transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                isActive ? "text-primary" : "text-muted-foreground hover:text-foreground"
              )}
              aria-current={isActive ? "page" : undefined}
            >
              {isActive && (
                <span className="absolute top-0 h-1 w-8 rounded-full brand-gradient" />
              )}
              <Icon className={cn("h-5 w-5 mb-0.5 transition-transform", isActive && "scale-110 text-primary")} />
              <span className="truncate max-w-[64px]">{item.label}</span>
            </Link>
          );
        })}
      </nav>
    </div>
  );
}
