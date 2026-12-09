import Link from "next/link";
import { Activity, ArrowRight, Camera, Dumbbell, Layers, MapPin, NotebookPen, ScanLine, ScanFace, ShieldCheck } from "lucide-react";
import { Navbar } from "@/components/layout/navbar";
import { Footer } from "@/components/layout/footer";

const steps = [
  { n: "01", title: "Entraînez-vous", text: "Le coach reconnaît l'exercice et compte vos répétitions tout seul." },
  { n: "02", title: "Photographiez", text: "L'IA détecte les aliments, estime les poids et calcule les macros." },
  { n: "03", title: "Suivez", text: "Tout arrive dans votre journal et votre tableau de bord." },
];

const figures = [
  { value: "33", label: "points du corps suivis", text: "Squelette estimé à chaque image pour juger l'amplitude et la posture." },
  { value: "103", label: "catégories d'aliments", text: "Chaque aliment de l'assiette est segmenté séparément." },
  { value: "101", label: "plats reconnus", text: "Le plat entier est identifié pour guider l'analyse." },
  { value: "100 %", label: "en local", text: "Caméra et photos sont analysées sur votre machine." },
];

const stack = [
  {
    icon: ScanFace,
    title: "Coach virtuel · FitMotion",
    text: "Estimation de pose MediaPipe et classification de l'exercice, comptage des répétitions et conseils en direct.",
  },
  {
    icon: Layers,
    title: "Analyse de repas",
    text: "Segmentation YOLOv8 (FoodSeg103), reconnaissance du plat (Food-101), poids estimés puis valeurs Ciqual.",
  },
  {
    icon: ShieldCheck,
    title: "Vous gardez la main",
    text: "Chaque détection se corrige en un clic : aliment, poids ou exercice. Un repas n'entre dans le journal qu'après votre validation.",
  },
];

export default function HomePage() {
  return (
    <div className="min-h-screen bg-background">
      <Navbar />

      {/* Héro */}
      <section className="mx-auto grid max-w-7xl gap-6 px-5 pb-6 pt-6 sm:px-8 lg:grid-cols-[1.15fr_1fr] lg:pt-12">
        <div className="flex flex-col justify-center gap-6">
          <span className="w-fit rounded-full bg-lime-400 px-3 py-1 text-xs font-semibold text-ink-900">
            Coach virtuel · Analyse de repas · Salles de sport
          </span>
          <h1 className="font-display text-5xl font-bold leading-[1.02] tracking-tight sm:text-6xl lg:text-7xl">
            Bougez mieux.
            <br />
            Mangez juste.
          </h1>
          <p className="max-w-xl text-lg text-muted-foreground">
            Un coach qui reconnaît vos exercices devant la caméra, une IA qui lit votre assiette, et un journal qui
            assemble le tout.
          </p>
          <div className="flex flex-wrap gap-3">
            <Link
              href="/register"
              className="inline-flex h-12 items-center gap-2 rounded-full btn-ink px-6 text-sm font-semibold"
            >
              Commencer gratuitement <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              href="/gyms"
              className="inline-flex h-12 items-center gap-2 rounded-full border border-input bg-card px-6 text-sm font-semibold hover:bg-muted"
            >
              <MapPin className="h-4 w-4" /> Trouver une salle
            </Link>
          </div>
        </div>

        {/* Carte de démonstration */}
        <div className="relative overflow-hidden rounded-[2rem] surface-ink p-6 sm:p-8">
          <div className="flex items-center justify-between">
            <span className="rounded-full bg-white/10 px-3 py-1 text-xs">Séance en cours</span>
            <span className="text-sm tabular-nums text-ink-300">12:48</span>
          </div>
          <p className="mt-10 text-sm text-ink-300">Exercice détecté</p>
          <p className="font-display text-3xl font-bold">
            Squat <span className="text-base text-lime-400">96 %</span>
          </p>
          <p className="mt-8 text-sm text-ink-300">Répétitions · série 2 / 3</p>
          <p className="font-display text-8xl font-bold leading-none tabular-nums">
            9<span className="text-4xl text-ink-500"> / 12</span>
          </p>
          <div className="mt-5 h-2 rounded-full bg-ink-700">
            <div className="h-2 w-3/4 rounded-full bg-lime-400" />
          </div>
          <div className="mt-6 rounded-2xl bg-lime-400 px-4 py-3 text-sm font-semibold text-ink-900">
            Descends davantage pour obtenir une amplitude contrôlée.
          </div>
        </div>
      </section>

      {/* Les trois piliers */}
      <section className="mx-auto grid max-w-7xl gap-4 px-5 py-6 sm:px-8 md:grid-cols-3">
        <Pillar
          href="/coach"
          icon={<Activity className="h-6 w-6" />}
          dark
          title="Coach virtuel"
          text="Détection automatique de l'exercice, comptage des répétitions et conseils de posture en direct."
          cta="Démarrer une séance"
        />
        <Pillar
          href="/nutrition/analyze"
          icon={<ScanLine className="h-6 w-6" />}
          lime
          title="Analyse de repas"
          text="Aliments segmentés, poids estimés, calories et macros d'après la table Ciqual. Vous gardez la main."
          cta="Analyser une photo"
        />
        <Pillar
          href="/gyms"
          icon={<Dumbbell className="h-6 w-6" />}
          title="Salles de sport"
          text="Carte des salles autour de vous, équipements, horaires et avis."
          cta="Explorer la carte"
        />
      </section>

      {/* Sous le capot */}
      <section className="mx-auto max-w-7xl px-5 py-12 sm:px-8">
        <div className="grid gap-8 lg:grid-cols-[1fr_1.4fr] lg:items-end">
          <div>
            <span className="text-sm font-semibold text-lime-700 dark:text-lime-400">Sous le capot</span>
            <h2 className="mt-2 font-display text-3xl font-bold tracking-tight sm:text-4xl">
              De vrais modèles de vision, pas des formulaires.
            </h2>
          </div>
          <p className="text-muted-foreground lg:pb-1">
            Chaque fonctionnalité repose sur un modèle entraîné et servi par une API dédiée. Le site les interroge
            directement, et les images ne quittent pas votre ordinateur.
          </p>
        </div>

        <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {figures.map((f) => (
            <div key={f.label} className="rounded-3xl border border-border bg-card p-6">
              <p className="font-display text-4xl font-bold tracking-tight tabular-nums">{f.value}</p>
              <p className="mt-1 text-sm font-semibold">{f.label}</p>
              <p className="mt-2 text-sm text-muted-foreground">{f.text}</p>
            </div>
          ))}
        </div>

        <div className="mt-4 grid gap-4 md:grid-cols-3">
          {stack.map(({ icon: Icon, title, text }) => (
            <div key={title} className="flex gap-4 rounded-3xl border border-border bg-card p-6">
              <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-muted">
                <Icon className="h-5 w-5" />
              </span>
              <div>
                <h3 className="font-semibold">{title}</h3>
                <p className="mt-1 text-sm text-muted-foreground">{text}</p>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Comment ça marche */}
      <section className="mx-auto max-w-7xl px-5 py-12 sm:px-8">
        <h2 className="font-display text-3xl font-bold tracking-tight sm:text-4xl">Comment ça marche</h2>
        <div className="mt-6 grid gap-4 md:grid-cols-3">
          {steps.map((s) => (
            <div key={s.n} className="rounded-3xl border border-border bg-card p-6">
              <span className="font-display text-sm font-bold text-lime-600">{s.n}</span>
              <h3 className="mt-3 font-display text-xl font-bold">{s.title}</h3>
              <p className="mt-2 text-sm text-muted-foreground">{s.text}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Appel final */}
      <section className="mx-auto max-w-7xl px-5 pb-16 sm:px-8">
        <div className="flex flex-col items-start justify-between gap-6 rounded-[2rem] bg-lime-400 p-8 text-ink-900 sm:flex-row sm:items-center sm:p-10">
          <div className="flex items-center gap-4">
            <span className="hidden h-14 w-14 items-center justify-center rounded-2xl bg-ink-900 text-lime-400 sm:flex">
              <Camera className="h-7 w-7" />
            </span>
            <div>
              <h2 className="font-display text-2xl font-bold sm:text-3xl">Prêt pour votre première séance ?</h2>
              <p className="mt-1 text-sm text-ink-700">Une webcam suffit. Les images restent sur votre ordinateur.</p>
            </div>
          </div>
          <Link
            href="/register"
            className="inline-flex h-12 items-center gap-2 rounded-full bg-ink-900 px-6 text-sm font-semibold text-white hover:bg-ink-700"
          >
            <NotebookPen className="h-4 w-4" /> Créer mon compte
          </Link>
        </div>
      </section>

      <Footer />
    </div>
  );
}

function Pillar({
  href,
  icon,
  title,
  text,
  cta,
  dark,
  lime,
}: {
  href: string;
  icon: React.ReactNode;
  title: string;
  text: string;
  cta: string;
  dark?: boolean;
  lime?: boolean;
}) {
  return (
    <Link
      href={href}
      className={`group flex flex-col gap-4 rounded-3xl p-6 transition-transform hover:-translate-y-0.5 ${
        dark ? "surface-ink" : lime ? "bg-lime-400 text-ink-900" : "border border-border bg-card"
      }`}
    >
      <span
        className={`flex h-12 w-12 items-center justify-center rounded-2xl ${
          dark ? "bg-lime-400 text-ink-900" : lime ? "bg-ink-900 text-lime-400" : "bg-muted"
        }`}
      >
        {icon}
      </span>
      <div>
        <h3 className="font-display text-xl font-bold">{title}</h3>
        <p className={`mt-2 text-sm ${dark ? "text-ink-300" : lime ? "text-ink-700" : "text-muted-foreground"}`}>{text}</p>
      </div>
      <span className="mt-auto inline-flex items-center gap-2 text-sm font-semibold">
        {cta} <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" />
      </span>
    </Link>
  );
}
