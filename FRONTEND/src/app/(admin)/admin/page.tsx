import React from "react";
import { PageHeader } from "@/components/ui/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Users, Dumbbell, ShieldCheck, Cpu } from "lucide-react";
import { StatCard } from "@/components/ui/stat-card";

export default function AdminDashboardPage() {
  return (
    <div className="space-y-8 animate-in fade-in-50 duration-300">
      <PageHeader
        title="Administration Smart NutriFit"
        description="Supervision globale des utilisateurs, des salles partenaires et de la passerelle IA."
        badge="Accès Restreint"
      />

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          title="Utilisateurs Actifs"
          value="1 248"
          description="+14% ce mois-ci"
          icon={Users}
        />
        <StatCard
          title="Salles Référencées"
          value="42"
          description="Dans 12 villes"
          icon={Dumbbell}
        />
        <StatCard
          title="Requêtes IA / Jour"
          value="8 920"
          description="Vision & Pose Estimation"
          icon={Cpu}
        />
        <StatCard
          title="Intégrité du Système"
          value="100%"
          description="Nginx + Spring + FastAPI"
          icon={ShieldCheck}
        />
      </div>

      <Card className="border-slate-800 bg-slate-900/60">
        <CardHeader>
          <CardTitle className="text-white text-base">Journal d&apos;activité récente</CardTitle>
        </CardHeader>
        <CardContent>
          <p className="text-sm text-slate-400">
            Tous les services de l&apos;architecture Smart NutriFit fonctionnent de manière nominale.
          </p>
        </CardContent>
      </Card>
    </div>
  );
}

