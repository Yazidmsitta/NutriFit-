"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  Flame,
  Dumbbell,
  Utensils,
  Activity,
  Bell,
  Camera,
  ChevronRight,
  Clock,
  Target,
  Trophy,
  TrendingUp,
  CheckCircle2,
  Info,
  AlertTriangle,
  Award,
  Calendar,
  Sparkles,
  X,
} from "lucide-react";
import {
  BarChart,
  Bar,
  LineChart,
  Line,
  AreaChart,
  Area,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
  RadarChart,
  Radar,
  PolarGrid,
  PolarAngleAxis,
  PolarRadiusAxis,
} from "recharts";
import { dashboardApiService } from "@/services/dashboard";
import { useAuth } from "@/hooks/useAuth";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { StatCard } from "@/components/ui/stat-card";
import { MacroRing } from "@/components/ui/macro-ring";
import { Skeleton } from "@/components/ui/skeleton";
import { ProgressBar } from "@/components/ui/progress-bar";
import type { Notification } from "@/types";

// ─── Notifications Dropdown ──────────────────────────────────────
function NotificationIcon({ type }: { type: Notification["type"] }) {
  switch (type) {
    case "achievement":
      return <Trophy className="h-4 w-4 text-amber-500" />;
    case "success":
      return <CheckCircle2 className="h-4 w-4 text-emerald-500" />;
    case "warning":
      return <AlertTriangle className="h-4 w-4 text-amber-500" />;
    default:
      return <Info className="h-4 w-4 text-blue-500" />;
  }
}

function NotificationBell() {
  const [isOpen, setIsOpen] = useState(false);
  const queryClient = useQueryClient();

  const { data: notifications = [] } = useQuery({
    queryKey: ["notifications"],
    queryFn: () => dashboardApiService.getNotifications(),
  });

  const markAllRead = useMutation({
    mutationFn: () => dashboardApiService.markAllNotificationsRead(),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notifications"] });
    },
  });

  const unreadCount = notifications.filter((n) => !n.read).length;

  return (
    <div className="relative">
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="relative flex h-10 w-10 items-center justify-center rounded-xl border border-border bg-card hover:bg-muted transition-colors"
        aria-label={`Notifications${unreadCount > 0 ? ` (${unreadCount} non lues)` : ""}`}
        data-testid="notifications-bell"
      >
        <Bell className="h-5 w-5 text-muted-foreground" />
        {unreadCount > 0 && (
          <span className="absolute -top-1 -right-1 flex h-5 w-5 items-center justify-center rounded-full bg-red-500 text-[10px] font-bold text-white">
            {unreadCount}
          </span>
        )}
      </button>

      {isOpen && (
        <>
          {/* Backdrop */}
          <div
            className="fixed inset-0 z-40"
            onClick={() => setIsOpen(false)}
          />
          {/* Dropdown */}
          <div className="absolute right-0 top-12 z-50 w-80 sm:w-96 rounded-2xl border border-border bg-card shadow-xl animate-in fade-in-50 slide-in-from-top-2 duration-200">
            <div className="flex items-center justify-between border-b border-border px-4 py-3">
              <h3 className="text-sm font-bold text-foreground">
                Notifications
              </h3>
              <div className="flex items-center gap-2">
                {unreadCount > 0 && (
                  <button
                    onClick={() => markAllRead.mutate()}
                    className="text-xs text-primary hover:underline font-medium"
                  >
                    Tout marquer lu
                  </button>
                )}
                <button
                  onClick={() => setIsOpen(false)}
                  className="text-muted-foreground hover:text-foreground"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
            </div>
            <div className="max-h-80 overflow-y-auto divide-y divide-border">
              {notifications.length === 0 ? (
                <div className="flex items-center justify-center py-8 text-sm text-muted-foreground">
                  Aucune notification
                </div>
              ) : (
                notifications.map((notif) => (
                  <div
                    key={notif.id}
                    className={`flex items-start gap-3 px-4 py-3 transition-colors hover:bg-muted/50 ${
                      !notif.read ? "bg-primary/5" : ""
                    }`}
                    data-testid={`notification-${notif.id}`}
                  >
                    <div className="mt-0.5 shrink-0">
                      <NotificationIcon type={notif.type} />
                    </div>
                    <div className="flex-1 min-w-0">
                      <p className="text-xs font-bold text-foreground">
                        {notif.title}
                      </p>
                      <p className="text-xs text-muted-foreground mt-0.5 line-clamp-2">
                        {notif.message}
                      </p>
                    </div>
                    {!notif.read && (
                      <div className="h-2 w-2 rounded-full bg-primary shrink-0 mt-1.5" />
                    )}
                  </div>
                ))
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
}

// ─── Main Dashboard ──────────────────────────────────────────────
export default function DashboardPage() {
  const { user } = useAuth();
  const [period, setPeriod] = useState<"week" | "month">("week");

  const { data: stats, isLoading } = useQuery({
    queryKey: ["dashboard-stats", period],
    queryFn: () => dashboardApiService.getStats(period),
  });

  const formatDuration = (seconds: number) => {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
  };

  const profile = user?.profile;
  const caloriesTarget = stats?.caloriesTarget || profile?.dailyCalories || 2000;

  return (
    <div className="space-y-8 animate-in fade-in-50 duration-300">
      {/* ── Header ── */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="space-y-1">
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-foreground">
            Bonjour, {user?.firstName || user?.name || "Athlète"} 👋
          </h1>
          <p className="text-sm text-muted-foreground">
            Voici le récapitulatif de votre nutrition et de vos entraînements.
          </p>
        </div>
        <div className="flex items-center gap-3">
          {/* Period Toggle */}
          <div
            className="flex rounded-xl border border-border bg-muted/50 p-1"
            data-testid="period-toggle"
          >
            <button
              onClick={() => setPeriod("week")}
              className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-all ${
                period === "week"
                  ? "bg-card text-foreground shadow-sm"
                  : "text-muted-foreground hover:text-foreground"
              }`}
              data-testid="period-week"
            >
              Semaine
            </button>
            <button
              onClick={() => setPeriod("month")}
              className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-all ${
                period === "month"
                  ? "bg-card text-foreground shadow-sm"
                  : "text-muted-foreground hover:text-foreground"
              }`}
              data-testid="period-month"
            >
              Mois
            </button>
          </div>
          <NotificationBell />
        </div>
      </div>

      {/* ── Loading Skeletons ── */}
      {isLoading && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[...Array(4)].map((_, i) => (
              <Skeleton key={i} className="h-32 rounded-xl" />
            ))}
          </div>
          <div className="grid gap-6 lg:grid-cols-2">
            <Skeleton className="h-80 rounded-2xl" />
            <Skeleton className="h-80 rounded-2xl" />
          </div>
          <div className="grid gap-6 lg:grid-cols-2">
            <Skeleton className="h-64 rounded-2xl" />
            <Skeleton className="h-64 rounded-2xl" />
          </div>
        </div>
      )}

      {stats && (
        <>
          {/* ── KPI Cards ── */}
          <div
            className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4"
            data-testid="kpi-grid"
          >
            <StatCard
              title="Calories du jour"
              value={`${stats.todayCalories.toLocaleString("fr-FR")} kcal`}
              description={`sur ${caloriesTarget.toLocaleString("fr-FR")} kcal`}
              icon={Flame}
              accent="nutrition"
              trend={{
                value: Math.round(
                  ((stats.todayCalories - caloriesTarget) / caloriesTarget) * 100
                ),
                isPositive: stats.todayCalories <= caloriesTarget,
                label: stats.todayCalories <= caloriesTarget ? "sous l'objectif" : "au-dessus",
              }}
            />
            <StatCard
              title={`Séances ${period === "week" ? "cette semaine" : "ce mois"}`}
              value={`${stats.weekSessions} / ${stats.weekSessionsTarget}`}
              description={
                stats.weekSessions >= stats.weekSessionsTarget
                  ? "Objectif atteint ! 🎉"
                  : "En bonne voie"
              }
              icon={Dumbbell}
              accent="gym"
            />
            <StatCard
              title="Répétitions valides"
              value={stats.weekValidReps.toString()}
              description={`Précision moy. ${stats.avgAccuracy}%`}
              icon={Target}
              accent="coach"
            />
            <StatCard
              title="Objectif global"
              value={`${stats.goalProgress}%`}
              description="Progression vers votre objectif"
              icon={TrendingUp}
              accent="nutrition"
              trend={{
                value: stats.goalProgress >= 70 ? 5 : -3,
                isPositive: stats.goalProgress >= 70,
              }}
            />
          </div>

          {/* ── Charts Row 1: Calories + Macros ── */}
          <div className="grid gap-6 lg:grid-cols-5">
            {/* Calories vs Objectif (wider) */}
            <Card
              className="lg:col-span-3 rounded-2xl shadow-sm"
              data-testid="chart-calories"
            >
              <CardHeader className="pb-2">
                <CardTitle className="text-base font-bold flex items-center gap-2">
                  <Flame className="h-5 w-5 text-amber-500" />
                  Calories vs Objectif
                </CardTitle>
              </CardHeader>
              <CardContent>
                <ResponsiveContainer width="100%" height={280}>
                  <BarChart
                    data={stats.caloriesHistory}
                    margin={{ top: 10, right: 10, left: -20, bottom: 0 }}
                  >
                    <CartesianGrid
                      strokeDasharray="3 3"
                      className="stroke-border"
                    />
                    <XAxis
                      dataKey="day"
                      tick={{ fontSize: 12 }}
                      className="fill-muted-foreground"
                    />
                    <YAxis
                      tick={{ fontSize: 12 }}
                      className="fill-muted-foreground"
                    />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "hsl(var(--card))",
                        borderColor: "hsl(var(--border))",
                        borderRadius: "0.75rem",
                        fontSize: "0.8rem",
                      }}
                      formatter={(value: number, name: string) => [
                        `${value} kcal`,
                        name === "consumed" ? "Consommées" : "Objectif",
                      ]}
                    />
                    <Legend
                      formatter={(value) =>
                        value === "consumed" ? "Consommées" : "Objectif"
                      }
                    />
                    <Bar
                      dataKey="consumed"
                      fill="hsl(142, 76%, 36%)"
                      radius={[6, 6, 0, 0]}
                      maxBarSize={40}
                    />
                    <Line
                      type="monotone"
                      dataKey="target"
                      stroke="hsl(var(--destructive))"
                      strokeWidth={2}
                      strokeDasharray="6 4"
                      dot={false}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>

            {/* Macros Donut */}
            <Card
              className="lg:col-span-2 rounded-2xl shadow-sm"
              data-testid="chart-macros"
            >
              <CardHeader className="pb-2">
                <CardTitle className="text-base font-bold flex items-center gap-2">
                  <Utensils className="h-5 w-5 text-emerald-500" />
                  Macronutriments
                </CardTitle>
              </CardHeader>
              <CardContent>
                <div className="flex flex-col items-center">
                  <ResponsiveContainer width="100%" height={200}>
                    <PieChart>
                      <Pie
                        data={stats.macrosBreakdown}
                        cx="50%"
                        cy="50%"
                        innerRadius={55}
                        outerRadius={80}
                        paddingAngle={4}
                        dataKey="value"
                        stroke="none"
                      >
                        {stats.macrosBreakdown.map((entry, index) => (
                          <Cell key={index} fill={entry.color} />
                        ))}
                      </Pie>
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "hsl(var(--card))",
                          borderColor: "hsl(var(--border))",
                          borderRadius: "0.75rem",
                          fontSize: "0.8rem",
                        }}
                        formatter={(value: number, name: string) => [
                          `${value}g`,
                          name,
                        ]}
                      />
                    </PieChart>
                  </ResponsiveContainer>
                  <div className="flex items-center gap-4 mt-2">
                    {stats.macrosBreakdown.map((m, i) => (
                      <div key={i} className="flex items-center gap-1.5">
                        <div
                          className="h-2.5 w-2.5 rounded-full"
                          style={{ backgroundColor: m.color }}
                        />
                        <span className="text-xs text-muted-foreground font-medium">
                          {m.name} {m.value}g
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>

          {/* ── Charts Row 2: Sessions + Exercise Progress ── */}
          <div className="grid gap-6 lg:grid-cols-2">
            {/* Sessions per week */}
            <Card
              className="rounded-2xl shadow-sm"
              data-testid="chart-sessions"
            >
              <CardHeader className="pb-2">
                <CardTitle className="text-base font-bold flex items-center gap-2">
                  <Dumbbell className="h-5 w-5 text-blue-500" />
                  Séances par semaine
                </CardTitle>
              </CardHeader>
              <CardContent>
                <ResponsiveContainer width="100%" height={240}>
                  <AreaChart
                    data={stats.sessionsPerWeek}
                    margin={{ top: 10, right: 10, left: -20, bottom: 0 }}
                  >
                    <defs>
                      <linearGradient
                        id="sessionsGrad"
                        x1="0"
                        y1="0"
                        x2="0"
                        y2="1"
                      >
                        <stop
                          offset="5%"
                          stopColor="hsl(216, 90%, 45%)"
                          stopOpacity={0.3}
                        />
                        <stop
                          offset="95%"
                          stopColor="hsl(216, 90%, 45%)"
                          stopOpacity={0}
                        />
                      </linearGradient>
                    </defs>
                    <CartesianGrid
                      strokeDasharray="3 3"
                      className="stroke-border"
                    />
                    <XAxis
                      dataKey="week"
                      tick={{ fontSize: 12 }}
                      className="fill-muted-foreground"
                    />
                    <YAxis
                      tick={{ fontSize: 12 }}
                      className="fill-muted-foreground"
                      allowDecimals={false}
                    />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "hsl(var(--card))",
                        borderColor: "hsl(var(--border))",
                        borderRadius: "0.75rem",
                        fontSize: "0.8rem",
                      }}
                      formatter={(value: number) => [
                        `${value} séance${value > 1 ? "s" : ""}`,
                        "Séances",
                      ]}
                    />
                    <Area
                      type="monotone"
                      dataKey="sessions"
                      stroke="hsl(216, 90%, 45%)"
                      strokeWidth={2.5}
                      fill="url(#sessionsGrad)"
                      dot={{ r: 4, fill: "hsl(216, 90%, 45%)" }}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>

            {/* Exercise Progress Radar */}
            <Card
              className="rounded-2xl shadow-sm"
              data-testid="chart-exercise-progress"
            >
              <CardHeader className="pb-2">
                <CardTitle className="text-base font-bold flex items-center gap-2">
                  <Activity className="h-5 w-5 text-purple-500" />
                  Progression par exercice
                </CardTitle>
              </CardHeader>
              <CardContent>
                <ResponsiveContainer width="100%" height={240}>
                  <RadarChart data={stats.exerciseProgress}>
                    <PolarGrid className="stroke-border" />
                    <PolarAngleAxis
                      dataKey="name"
                      tick={{ fontSize: 11 }}
                      className="fill-muted-foreground"
                    />
                    <PolarRadiusAxis
                      angle={30}
                      domain={[0, 100]}
                      tick={{ fontSize: 10 }}
                      className="fill-muted-foreground"
                    />
                    <Radar
                      name="Précision"
                      dataKey="accuracy"
                      stroke="hsl(262, 83%, 50%)"
                      fill="hsl(262, 83%, 50%)"
                      fillOpacity={0.2}
                      strokeWidth={2}
                    />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "hsl(var(--card))",
                        borderColor: "hsl(var(--border))",
                        borderRadius: "0.75rem",
                        fontSize: "0.8rem",
                      }}
                      formatter={(value: number) => [`${value}%`, "Précision"]}
                    />
                  </RadarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>
          </div>

          {/* ── Macronutriments Rings ── */}
          <Card className="rounded-2xl shadow-sm" data-testid="macro-rings">
            <CardHeader className="pb-2">
              <CardTitle className="text-base font-bold">
                Équilibre des macronutriments du jour
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="flex flex-wrap items-center justify-around gap-6 py-4">
                <MacroRing
                  label="Calories"
                  current={stats.todayCalories}
                  target={stats.caloriesTarget}
                  unit="kcal"
                  color="#F59E0B"
                  size={120}
                />
                <MacroRing
                  label="Protéines"
                  current={stats.todayProtein}
                  target={stats.proteinTarget}
                  unit="g"
                  color="#16A34A"
                  size={120}
                />
                <MacroRing
                  label="Glucides"
                  current={stats.todayCarbs}
                  target={stats.carbsTarget}
                  unit="g"
                  color="#0B5ED7"
                  size={120}
                />
                <MacroRing
                  label="Lipides"
                  current={stats.todayFat}
                  target={stats.fatTarget}
                  unit="g"
                  color="#6D28D9"
                  size={120}
                />
              </div>
            </CardContent>
          </Card>

          {/* ── Recent Activity: Meals + Sessions ── */}
          <div className="grid gap-6 lg:grid-cols-2">
            {/* Recent Meals */}
            <Card
              className="rounded-2xl shadow-sm"
              data-testid="recent-meals"
            >
              <CardHeader className="pb-2">
                <div className="flex items-center justify-between">
                  <CardTitle className="text-base font-bold flex items-center gap-2">
                    <Utensils className="h-5 w-5 text-emerald-500" />
                    Repas récents
                  </CardTitle>
                  <Link
                    href="/journal"
                    className="text-xs text-primary font-medium hover:underline inline-flex items-center gap-1"
                  >
                    Voir tout <ChevronRight className="h-3 w-3" />
                  </Link>
                </div>
              </CardHeader>
              <CardContent className="space-y-3">
                {stats.recentMeals.length === 0 ? (
                  <p className="text-sm text-muted-foreground text-center py-6">
                    Aucun repas enregistré récemment
                  </p>
                ) : (
                  stats.recentMeals.map((meal) => (
                    <div
                      key={meal.id}
                      className="flex items-center gap-3 p-3 rounded-xl bg-muted/30 hover:bg-muted/50 transition-colors"
                    >
                      <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-50 text-emerald-600 dark:bg-emerald-950/40 dark:text-emerald-400 shrink-0">
                        <Utensils className="h-4 w-4" />
                      </div>
                      <div className="flex-1 min-w-0">
                        <p className="text-sm font-bold text-foreground">
                          {meal.type}
                        </p>
                        <p className="text-xs text-muted-foreground truncate">
                          {meal.items.join(", ")}
                        </p>
                      </div>
                      <div className="text-right shrink-0">
                        <p className="text-sm font-bold text-foreground tabular-nums">
                          {meal.calories} kcal
                        </p>
                        <p className="text-[10px] text-muted-foreground">
                          {meal.date}
                        </p>
                      </div>
                    </div>
                  ))
                )}
              </CardContent>
            </Card>

            {/* Recent Sessions */}
            <Card
              className="rounded-2xl shadow-sm"
              data-testid="recent-sessions"
            >
              <CardHeader className="pb-2">
                <div className="flex items-center justify-between">
                  <CardTitle className="text-base font-bold flex items-center gap-2">
                    <Dumbbell className="h-5 w-5 text-purple-500" />
                    Séances récentes
                  </CardTitle>
                  <Link
                    href="/coach/history"
                    className="text-xs text-primary font-medium hover:underline inline-flex items-center gap-1"
                  >
                    Voir tout <ChevronRight className="h-3 w-3" />
                  </Link>
                </div>
              </CardHeader>
              <CardContent className="space-y-3">
                {stats.recentSessions.length === 0 ? (
                  <p className="text-sm text-muted-foreground text-center py-6">
                    Aucune séance récente
                  </p>
                ) : (
                  stats.recentSessions.map((session) => (
                    <Link
                      key={session.id}
                      href={`/coach/summary/${session.id}`}
                      className="block"
                    >
                      <div className="flex items-center gap-3 p-3 rounded-xl bg-muted/30 hover:bg-muted/50 transition-colors">
                        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-purple-50 text-purple-600 dark:bg-purple-950/40 dark:text-purple-400 shrink-0">
                          <Dumbbell className="h-4 w-4" />
                        </div>
                        <div className="flex-1 min-w-0">
                          <p className="text-sm font-bold text-foreground">
                            {session.exerciseName}
                          </p>
                          <div className="flex items-center gap-2 text-xs text-muted-foreground">
                            <span className="inline-flex items-center gap-1">
                              <Clock className="h-3 w-3" />
                              {formatDuration(session.duration)}
                            </span>
                            {session.totalReps > 0 && (
                              <span>{session.totalReps} reps</span>
                            )}
                          </div>
                        </div>
                        <div className="text-right shrink-0">
                          <p
                            className={`text-sm font-bold tabular-nums ${
                              session.accuracyScore >= 90
                                ? "text-emerald-600 dark:text-emerald-400"
                                : session.accuracyScore >= 70
                                ? "text-amber-600 dark:text-amber-400"
                                : "text-red-600 dark:text-red-400"
                            }`}
                          >
                            {session.accuracyScore}%
                          </p>
                          <p className="text-[10px] text-muted-foreground">
                            {session.date}
                          </p>
                        </div>
                      </div>
                    </Link>
                  ))
                )}
              </CardContent>
            </Card>
          </div>

          {/* ── Quick Actions ── */}
          <Card
            className="rounded-2xl shadow-sm"
            data-testid="quick-actions"
          >
            <CardHeader className="pb-2">
              <CardTitle className="text-base font-bold flex items-center gap-2">
                <Sparkles className="h-5 w-5 text-amber-500" />
                Actions rapides
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <Link href="/nutrition/analyze">
                  <div className="flex flex-col items-center gap-2 p-4 rounded-xl border border-border hover:border-emerald-300 hover:bg-emerald-50/50 dark:hover:border-emerald-700 dark:hover:bg-emerald-950/20 transition-all cursor-pointer group">
                    <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-emerald-100 text-emerald-600 dark:bg-emerald-950/40 dark:text-emerald-400 group-hover:scale-110 transition-transform">
                      <Camera className="h-6 w-6" />
                    </div>
                    <span className="text-xs font-bold text-foreground text-center">
                      Analyser un repas
                    </span>
                  </div>
                </Link>

                <Link href="/coach">
                  <div className="flex flex-col items-center gap-2 p-4 rounded-xl border border-border hover:border-purple-300 hover:bg-purple-50/50 dark:hover:border-purple-700 dark:hover:bg-purple-950/20 transition-all cursor-pointer group">
                    <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-purple-100 text-purple-600 dark:bg-purple-950/40 dark:text-purple-400 group-hover:scale-110 transition-transform">
                      <Activity className="h-6 w-6" />
                    </div>
                    <span className="text-xs font-bold text-foreground text-center">
                      Coach virtuel
                    </span>
                  </div>
                </Link>

                <Link href="/gyms">
                  <div className="flex flex-col items-center gap-2 p-4 rounded-xl border border-border hover:border-blue-300 hover:bg-blue-50/50 dark:hover:border-blue-700 dark:hover:bg-blue-950/20 transition-all cursor-pointer group">
                    <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-blue-100 text-blue-600 dark:bg-blue-950/40 dark:text-blue-400 group-hover:scale-110 transition-transform">
                      <Dumbbell className="h-6 w-6" />
                    </div>
                    <span className="text-xs font-bold text-foreground text-center">
                      Trouver une salle
                    </span>
                  </div>
                </Link>

                <Link href="/journal">
                  <div className="flex flex-col items-center gap-2 p-4 rounded-xl border border-border hover:border-amber-300 hover:bg-amber-50/50 dark:hover:border-amber-700 dark:hover:bg-amber-950/20 transition-all cursor-pointer group">
                    <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-amber-100 text-amber-600 dark:bg-amber-950/40 dark:text-amber-400 group-hover:scale-110 transition-transform">
                      <Calendar className="h-6 w-6" />
                    </div>
                    <span className="text-xs font-bold text-foreground text-center">
                      Journal alimentaire
                    </span>
                  </div>
                </Link>
              </div>
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}
