import { Dumbbell, Utensils, Activity, ArrowRight, ShieldCheck, Sparkles } from "lucide-react";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export default function HomePage() {
  return (
    <div className="flex flex-col gap-16 py-12 md:py-20">
      {/* Hero Section */}
      <section className="container flex flex-col items-center text-center gap-6 max-w-4xl">
        <div className="inline-flex items-center gap-2 rounded-full border border-primary/20 bg-primary/10 px-4 py-1.5 text-xs font-semibold text-primary">
          <Sparkles className="h-3.5 w-3.5" />
          <span>Smart NutriFit • IA & Santé Connectée</span>
        </div>
        <h1 className="text-4xl font-extrabold tracking-tight sm:text-5xl md:text-6xl text-foreground">
          Votre santé, nutrition et fitness guidés par l&apos;
          <span className="text-primary underline decoration-secondary decoration-wavy">
            Intelligence Artificielle
          </span>
        </h1>
        <p className="max-w-2xl text-lg text-muted-foreground sm:text-xl">
          Trouvez la salle de sport idéale, analysez vos repas en un instant par vision par
          ordinateur et entraînez-vous avec notre coach virtuel en temps réel.
        </p>
        <div className="flex flex-wrap items-center justify-center gap-4 pt-4">
          <Link href="/register">
            <Button size="lg" className="gap-2">
              Commencer l&apos;aventure <ArrowRight className="h-4 w-4" />
            </Button>
          </Link>
          <Link href="/gyms">
            <Button variant="outline" size="lg">
              Explorer les salles de sport
            </Button>
          </Link>
        </div>
      </section>

      {/* Pillars / Features Overview */}
      <section className="container max-w-6xl">
        <div className="grid gap-6 md:grid-cols-3">
          <Card className="hover:shadow-md transition-shadow">
            <CardHeader>
              <div className="flex h-12 w-12 items-center justify-center rounded-lg bg-primary/10 text-primary mb-2">
                <Dumbbell className="h-6 w-6" />
              </div>
              <CardTitle>Salles de Sport & Équipements</CardTitle>
              <CardDescription>
                Localisation interactive sur carte OpenStreetMap, avis vérifiés et abonnements en
                ligne.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <Link href="/gyms" className="text-sm font-medium text-primary hover:underline">
                Rechercher autour de moi →
              </Link>
            </CardContent>
          </Card>

          <Card className="hover:shadow-md transition-shadow">
            <CardHeader>
              <div className="flex h-12 w-12 items-center justify-center rounded-lg bg-secondary/10 text-secondary mb-2">
                <Utensils className="h-6 w-6" />
              </div>
              <CardTitle>Nutrition & Scan Intelligent</CardTitle>
              <CardDescription>
                Détection automatique des aliments par caméra, calcul instantané des macronutriments
                et journal de bord.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <Link href="/nutrition" className="text-sm font-medium text-secondary hover:underline">
                Accéder au journal →
              </Link>
            </CardContent>
          </Card>

          <Card className="hover:shadow-md transition-shadow">
            <CardHeader>
              <div className="flex h-12 w-12 items-center justify-center rounded-lg bg-accent/10 text-accent mb-2">
                <Activity className="h-6 w-6" />
              </div>
              <CardTitle>Coach Virtuel MediaPipe</CardTitle>
              <CardDescription>
                Correction de posture en temps réel, comptage automatique de répétitions et analyse
                de forme physique.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <Link href="/coach" className="text-sm font-medium text-accent hover:underline">
                Démarrer une session →
              </Link>
            </CardContent>
          </Card>
        </div>
      </section>

      {/* Tech Architecture badge */}
      <section className="container max-w-4xl text-center">
        <div className="rounded-2xl border border-border/80 bg-muted/40 p-6 flex flex-col items-center gap-3">
          <div className="flex items-center gap-2 font-semibold text-foreground">
            <ShieldCheck className="h-5 w-5 text-secondary" />
            <span>Architecture & Sécurité</span>
          </div>
          <p className="text-sm text-muted-foreground max-w-xl">
            Passerelle Nginx Reverse Proxy • Backend Spring Boot avec JWT • Microservices IA FastAPI
            • Frontend Next.js 14 App Router optimisé Standalone Docker.
          </p>
        </div>
      </section>
    </div>
  );
}

