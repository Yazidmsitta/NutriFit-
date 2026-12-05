"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  ShieldAlert,
  Users,
  Dumbbell,
  BarChart3,
  Settings,
  ArrowLeft,
  LogOut,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { useAuth } from "@/hooks/useAuth";

const adminNavItems = [
  {
    label: "Vue d'ensemble",
    href: "/admin",
    icon: BarChart3,
  },
  {
    label: "Utilisateurs",
    href: "/admin/users",
    icon: Users,
  },
  {
    label: "Gestion Salles",
    href: "/admin/gyms",
    icon: Dumbbell,
  },
  {
    label: "Paramètres Système",
    href: "/admin/settings",
    icon: Settings,
  },
];

export default function AdminLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const { user, logout } = useAuth();

  return (
    <div className="flex min-h-screen bg-slate-950 text-slate-100">
      {/* Dark Administrator Sidebar */}
      <aside
        className="w-64 border-r border-slate-800 bg-slate-900/90 flex flex-col fixed inset-y-0 z-40"
        aria-label="Navigation Administration"
      >
        {/* Header */}
        <div className="h-16 flex items-center px-6 border-b border-slate-800 gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-rose-600 text-white shadow-sm">
            <ShieldAlert className="h-5 w-5" />
          </div>
          <div className="flex flex-col">
            <span className="font-bold text-sm tracking-wide text-white">Smart NutriFit</span>
            <span className="text-[11px] text-rose-400 font-semibold uppercase tracking-wider">
              Administration
            </span>
          </div>
        </div>

        {/* Back to App Link */}
        <div className="px-4 pt-4">
          <Link
            href="/dashboard"
            className="flex items-center gap-2 text-xs font-medium text-slate-400 hover:text-white px-3 py-2 rounded-lg bg-slate-800/60 hover:bg-slate-800 transition-colors"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span>Retour à l&apos;application</span>
          </Link>
        </div>

        {/* Navigation */}
        <nav className="flex-1 px-3 py-6 space-y-1.5 overflow-y-auto">
          {adminNavItems.map((item) => {
            const Icon = item.icon;
            const isActive =
              pathname === item.href ||
              (item.href !== "/admin" && pathname?.startsWith(item.href));

            return (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-rose-500",
                  isActive
                    ? "bg-rose-600 text-white font-semibold shadow-md"
                    : "text-slate-400 hover:bg-slate-800 hover:text-white"
                )}
                aria-current={isActive ? "page" : undefined}
              >
                <Icon className="h-4 w-4" />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>

        {/* Footer Admin info */}
        <div className="p-4 border-t border-slate-800 flex items-center justify-between">
          <div className="flex items-center gap-2.5 overflow-hidden">
            <div className="h-8 w-8 rounded-full bg-rose-950 text-rose-300 border border-rose-800 flex items-center justify-center font-bold text-xs shrink-0">
              {user?.firstName?.[0] || "A"}
            </div>
            <div className="truncate">
              <p className="text-xs font-medium text-slate-200 truncate">
                {user ? `${user.firstName} ${user.lastName}` : "Administrateur"}
              </p>
              <p className="text-[10px] text-rose-400 font-semibold uppercase">Superadmin</p>
            </div>
          </div>

          <button
            onClick={() => logout()}
            type="button"
            className="p-1.5 text-slate-400 hover:text-rose-400 transition-colors rounded-lg focus-visible:ring-2 focus-visible:ring-rose-500"
            title="Déconnexion"
            aria-label="Se déconnecter"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </aside>

      {/* Main Admin Content area */}
      <div className="flex-1 pl-64 min-w-0">
        <header className="h-16 border-b border-slate-800 bg-slate-900/40 px-8 flex items-center justify-between">
          <div className="flex items-center gap-2 text-xs text-slate-400">
            <span>Admin</span>
            <span>/</span>
            <span className="text-slate-200 font-medium">Panneau de contrôle</span>
          </div>
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-emerald-950/60 text-emerald-400 border border-emerald-800 text-[11px] font-medium">
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse" />
            Gateway & Services IA Actifs
          </span>
        </header>

        <main className="p-8 max-w-7xl mx-auto">{children}</main>
      </div>
    </div>
  );
}

