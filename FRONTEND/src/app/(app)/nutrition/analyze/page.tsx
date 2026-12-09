"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  Calculator,
  Camera,
  Check,
  ImagePlus,
  Loader2,
  Plus,
  Printer,
  RefreshCw,
  Trash2,
  X,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import {
  Analysis,
  Catalog,
  Corrections,
  ManualResult,
  MealApiError,
  mealDetectionService,
  MealHealth,
  Nutrients,
  Portion,
} from "@/services/meal-detection";
import { nutritionApiService, CreateMealPayload } from "@/services/nutrition";

type Mode = "photo" | "manual";
type MealType = CreateMealPayload["mealType"];

interface PortionDraft {
  key: string;
  manual: boolean;
  removed: boolean;
  class_id: number;
  food_code: string;
  grams: string;
}

interface ManualDraft {
  id: number;
  name: string;
  food_code: string;
  grams: string;
}

const MEAL_TYPES: { value: MealType; label: string }[] = [
  { value: "BREAKFAST", label: "Petit-déjeuner" },
  { value: "LUNCH", label: "Déjeuner" },
  { value: "DINNER", label: "Dîner" },
  { value: "SNACK", label: "Collation" },
];

function defaultMealType(): MealType {
  const h = new Date().getHours();
  if (h < 11) return "BREAKFAST";
  if (h < 15) return "LUNCH";
  if (h < 18) return "SNACK";
  return "DINNER";
}

function todayIso() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

const round = (n: number) => Math.round(n * 10) / 10;

function draftsFrom(analysis: Analysis): PortionDraft[] {
  return analysis.portions.map((p) => ({
    key: p.key,
    manual: p.manual,
    removed: false,
    class_id: p.class_id,
    food_code: p.food_code ?? "",
    grams: p.grams != null ? String(Math.round(p.grams)) : "",
  }));
}

function parseGrams(value: string): number | null {
  const n = Number(value.replace(",", "."));
  return value.trim() !== "" && Number.isFinite(n) && n >= 0 ? n : null;
}

export default function AnalyzeMealPage() {
  const router = useRouter();
  const fileInput = React.useRef<HTMLInputElement>(null);
  const cameraInput = React.useRef<HTMLInputElement>(null);

  const [mode, setMode] = React.useState<Mode>("photo");
  const [health, setHealth] = React.useState<MealHealth | null>(null);
  const [healthError, setHealthError] = React.useState<string | null>(null);
  const [catalog, setCatalog] = React.useState<Catalog | null>(null);

  const [photoUrl, setPhotoUrl] = React.useState<string | null>(null);
  const [busy, setBusy] = React.useState<"analyse" | "recalculate" | "save" | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [analysis, setAnalysis] = React.useState<Analysis | null>(null);
  const [drafts, setDrafts] = React.useState<PortionDraft[]>([]);
  const [useMarker, setUseMarker] = React.useState(false);
  const [dirty, setDirty] = React.useState(false);
  const [mealType, setMealType] = React.useState<MealType>(defaultMealType);
  const [previewVersion, setPreviewVersion] = React.useState(0);

  React.useEffect(() => {
    mealDetectionService
      .health()
      .then(setHealth)
      .catch((e: Error) => setHealthError(e.message));
    mealDetectionService
      .catalog()
      .then(setCatalog)
      .catch(() => undefined);
  }, []);

  React.useEffect(() => () => {
    if (photoUrl) URL.revokeObjectURL(photoUrl);
  }, [photoUrl]);

  const classes = React.useMemo(
    () => [...(catalog?.classes ?? [])].sort((a, b) => a.name_fr.localeCompare(b.name_fr, "fr")),
    [catalog]
  );
  const foods = React.useMemo(
    () => [...(catalog?.foods ?? [])].sort((a, b) => a.label.localeCompare(b.label, "fr")),
    [catalog]
  );

  const reset = () => {
    setAnalysis(null);
    setDrafts([]);
    setPhotoUrl(null);
    setError(null);
    setDirty(false);
    setUseMarker(false);
  };

  const onFile = async (file: File | undefined) => {
    if (!file) return;
    if (!/^image\/(jpeg|png)$/.test(file.type)) {
      setError("Choisissez une photo au format JPEG ou PNG.");
      return;
    }
    reset();
    setPhotoUrl(URL.createObjectURL(file));
    setBusy("analyse");
    try {
      const result = await mealDetectionService.analyse(file);
      setAnalysis(result);
      setDrafts(draftsFrom(result));
      setUseMarker(result.marker_detected);
    } catch (e) {
      setError(e instanceof MealApiError ? e.message : "L'analyse a échoué.");
    } finally {
      setBusy(null);
    }
  };

  const updateDraft = (key: string, patch: Partial<PortionDraft>) => {
    setDrafts((all) => all.map((d) => (d.key === key ? { ...d, ...patch } : d)));
    setDirty(true);
  };

  const addManualPortion = () => {
    const first = classes[0];
    if (!first) return;
    setDrafts((all) => [
      ...all,
      { key: `new-${Date.now()}`, manual: true, removed: false, class_id: first.id, food_code: first.suggested_food ?? "", grams: "" },
    ]);
    setDirty(true);
  };

  const recalculate = async (): Promise<Analysis | null> => {
    if (!analysis) return null;
    const corrections: Corrections = { portions: [], manual: [], use_marker: useMarker };
    for (const d of drafts) {
      if (d.manual) {
        if (!d.removed) corrections.manual.push({ class_id: d.class_id, food_code: d.food_code || null, grams: parseGrams(d.grams) });
      } else {
        corrections.portions.push({
          key: d.key,
          class_id: d.removed ? null : d.class_id,
          food_code: d.food_code || null,
          grams: parseGrams(d.grams),
        });
      }
    }
    setBusy("recalculate");
    setError(null);
    try {
      const result = await mealDetectionService.recalculate(analysis.job_id, corrections);
      setAnalysis(result);
      setDrafts(draftsFrom(result));
      setDirty(false);
      setPreviewVersion((v) => v + 1);
      return result;
    } catch (e) {
      setError(e instanceof MealApiError ? e.message : "Le recalcul a échoué.");
      return null;
    } finally {
      setBusy(null);
    }
  };

  const save = async () => {
    let current = analysis;
    if (dirty) current = await recalculate();
    if (!current) return;
    const items = current.portions
      .filter((p) => p.status === "calculated" && p.nutrients)
      .map((p) => ({
        name: p.reference_label || p.name_fr,
        calories: round(p.nutrients!.kcal),
        protein: round(p.nutrients!.protein_g),
        carbs: round(p.nutrients!.carbs_g),
        fat: round(p.nutrients!.fat_g),
        quantityInGrams: Math.round(p.grams ?? 0),
      }));
    if (!items.length) {
      setError("Aucun aliment calculé à enregistrer. Complétez les aliments et les poids.");
      return;
    }
    setBusy("save");
    await nutritionApiService.saveMeal({ date: todayIso(), mealType, items });
    setBusy(null);
    router.push("/journal");
  };

  const unavailable = healthError !== null || (health !== null && !health.ready);

  return (
    <div className="flex flex-col gap-6">
      <header className="flex flex-col gap-4 xl:flex-row xl:items-end xl:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="font-display text-3xl font-bold tracking-tight sm:text-4xl">Analyse de repas</h1>
            <span className="rounded-full bg-lime-400 px-3 py-1 text-xs font-semibold text-ink-900">IA</span>
          </div>
          <p className="mt-2 max-w-2xl text-sm text-muted-foreground">
            Photo → aliments détectés → poids estimés → calories et macros (table Ciqual). Vous corrigez, puis vous
            enregistrez dans le journal.
          </p>
        </div>
        <div className="flex shrink-0 flex-wrap items-center gap-2">
          <div className="inline-flex rounded-full border border-border bg-card p-1" role="tablist">
            {(
              [
                ["photo", "Photo", Camera],
                ["manual", "Calcul manuel", Calculator],
              ] as const
            ).map(([value, label, Icon]) => (
              <button
                key={value}
                role="tab"
                aria-selected={mode === value}
                onClick={() => setMode(value)}
                className={cn(
                  "inline-flex h-9 items-center gap-2 rounded-full px-4 text-sm font-semibold",
                  mode === value ? "bg-ink-900 text-white dark:bg-lime-400 dark:text-ink-900" : "text-muted-foreground hover:text-foreground"
                )}
              >
                <Icon className="h-4 w-4" />
                {label}
              </button>
            ))}
          </div>
          <a
            href={mealDetectionService.markerUrl()}
            target="_blank"
            rel="noreferrer"
            className="inline-flex h-[46px] items-center rounded-full border border-border bg-card px-4 text-sm font-semibold hover:bg-muted"
          >
            <Printer className="mr-2 h-4 w-4" />
            Marqueur ArUco
          </a>
        </div>
      </header>

      {healthError && <Notice title="Service de détection indisponible">{healthError}</Notice>}
      {health && !health.ready && (
        <Notice title="Les modèles de détection ne sont pas installés">
          Le service tourne, mais ces fichiers de poids manquent :
          <ul className="mt-2 list-disc pl-5 font-mono text-xs">
            {health.missing_weights.map((w) => (
              <li key={w}>{w}</li>
            ))}
          </ul>
          <p className="mt-2">Le calcul manuel reste disponible en attendant.</p>
        </Notice>
      )}

      {mode === "manual" ? (
        <ManualCalculator foods={foods} mealType={mealType} setMealType={setMealType} onSaved={() => router.push("/journal")} />
      ) : !analysis ? (
        <section
          className={cn(
            "flex min-h-[420px] flex-col items-center justify-center gap-5 overflow-hidden rounded-3xl border-2 border-dashed border-border bg-card p-8 text-center",
            busy === "analyse" && "border-solid"
          )}
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault();
            if (!unavailable && !busy) void onFile(e.dataTransfer.files?.[0]);
          }}
        >
          {busy === "analyse" ? (
            <>
              {photoUrl && (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={photoUrl} alt="Photo du repas" className="max-h-64 rounded-2xl object-contain opacity-70" />
              )}
              <div className="flex items-center gap-3 font-semibold">
                <Loader2 className="h-5 w-5 animate-spin" />
                Analyse en cours…
              </div>
              <p className="max-w-sm text-sm text-muted-foreground">
                Segmentation des aliments, estimation des poids puis calcul nutritionnel. Sur processeur, cela peut prendre
                jusqu&apos;à une minute.
              </p>
            </>
          ) : (
            <>
              <span className="flex h-16 w-16 items-center justify-center rounded-2xl bg-lime-400 text-ink-900">
                <ImagePlus className="h-8 w-8" />
              </span>
              <div>
                <h2 className="font-display text-2xl font-bold">Photographiez votre assiette</h2>
                <p className="mt-1 max-w-md text-sm text-muted-foreground">
                  Prenez la photo du dessus, assiette entière visible. Posez le marqueur ArUco à côté pour des poids plus
                  précis.
                </p>
              </div>
              <div className="flex flex-wrap justify-center gap-3">
                <Button onClick={() => fileInput.current?.click()} disabled={unavailable}>
                  <ImagePlus className="mr-2 h-4 w-4" />
                  Choisir une photo
                </Button>
                <Button variant="outline" onClick={() => cameraInput.current?.click()} disabled={unavailable}>
                  <Camera className="mr-2 h-4 w-4" />
                  Prendre une photo
                </Button>
              </div>
              <p className="text-xs text-muted-foreground">JPEG ou PNG, 20 Mo maximum · ou glissez-la ici</p>
              {error && <p className="text-sm font-medium text-destructive">{error}</p>}
            </>
          )}
          <input ref={fileInput} type="file" accept="image/jpeg,image/png" className="hidden" onChange={(e) => void onFile(e.target.files?.[0])} />
          <input ref={cameraInput} type="file" accept="image/jpeg,image/png" capture="environment" className="hidden" onChange={(e) => void onFile(e.target.files?.[0])} />
        </section>
      ) : (
        <section className="flex flex-col gap-5 lg:flex-row">
          {/* Image */}
          <div className="flex flex-col gap-3 lg:w-[42%]">
            <div className="overflow-hidden rounded-3xl surface-ink">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={`${mealDetectionService.previewUrl(analysis)}?v=${previewVersion}`}
                alt="Aliments détectés sur la photo"
                className="w-full object-contain"
              />
            </div>
            <div className="flex flex-wrap gap-2 text-xs">
              <Chip>{analysis.marker_detected ? "Marqueur détecté" : "Pas de marqueur"}</Chip>
              {analysis.mass.grams != null && <Chip>Poids total estimé {Math.round(analysis.mass.grams)} g</Chip>}
              <Chip>Calcul sur {analysis.device ?? "cpu"}</Chip>
            </div>
            {analysis.marker_detected && (
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={useMarker}
                  onChange={(e) => {
                    setUseMarker(e.target.checked);
                    setDirty(true);
                  }}
                  className="h-4 w-4 accent-lime-500"
                />
                Utiliser le marqueur pour mesurer les surfaces
              </label>
            )}
            <Button variant="outline" onClick={reset}>
              <ImagePlus className="mr-2 h-4 w-4" />
              Nouvelle photo
            </Button>
          </div>

          {/* Résultats */}
          <div className="flex flex-1 flex-col gap-4">
            {analysis.warnings.length > 0 && (
              <ul className="space-y-1 rounded-2xl bg-amber-50 p-4 text-sm text-amber-900 dark:bg-amber-500/10 dark:text-amber-200">
                {analysis.warnings.map((w) => (
                  <li key={w} className="flex gap-2">
                    <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                    {w}
                  </li>
                ))}
              </ul>
            )}

            <div className="rounded-3xl border border-border bg-card">
              <div className="flex items-center justify-between border-b border-border px-5 py-4">
                <h2 className="font-display text-lg font-bold">Aliments détectés</h2>
                <StatusBadge status={analysis.status} />
              </div>
              <ul className="divide-y divide-border">
                {drafts.map((draft) => {
                  const portion = analysis.portions.find((p) => p.key === draft.key);
                  return (
                    <PortionRow
                      key={draft.key}
                      draft={draft}
                      portion={portion}
                      classes={classes}
                      foods={foods}
                      onChange={(patch) => updateDraft(draft.key, patch)}
                    />
                  );
                })}
                {drafts.length === 0 && <li className="px-5 py-6 text-sm text-muted-foreground">Aucun aliment détecté. Ajoutez-les à la main.</li>}
              </ul>
              <div className="flex flex-wrap gap-2 border-t border-border px-5 py-4">
                <Button variant="outline" size="sm" onClick={addManualPortion} disabled={!classes.length}>
                  <Plus className="mr-1 h-4 w-4" />
                  Ajouter un aliment oublié
                </Button>
                <Button variant="outline" size="sm" onClick={() => void recalculate()} disabled={!dirty || busy !== null}>
                  <RefreshCw className={cn("mr-1 h-4 w-4", busy === "recalculate" && "animate-spin")} />
                  Recalculer
                </Button>
              </div>
            </div>

            {error && <p className="text-sm font-medium text-destructive">{error}</p>}

            <TotalsBar totals={analysis.totals} stale={dirty}>
              <select
                value={mealType}
                onChange={(e) => setMealType(e.target.value as MealType)}
                className="h-11 rounded-full border border-ink-700 bg-ink-800 px-4 text-sm text-white"
                aria-label="Type de repas"
              >
                {MEAL_TYPES.map((t) => (
                  <option key={t.value} value={t.value}>
                    {t.label}
                  </option>
                ))}
              </select>
              <Button variant="secondary" onClick={() => void save()} isLoading={busy === "save" || busy === "recalculate"} disabled={busy !== null}>
                <Check className="mr-2 h-4 w-4" />
                Enregistrer
              </Button>
            </TotalsBar>
          </div>
        </section>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ */

function PortionRow({
  draft,
  portion,
  classes,
  foods,
  onChange,
}: {
  draft: PortionDraft;
  portion: Portion | undefined;
  classes: Catalog["classes"];
  foods: Catalog["foods"];
  onChange: (patch: Partial<PortionDraft>) => void;
}) {
  const alternatives = portion?.alternatives ?? [];
  const pickClass = (id: number) => {
    const suggested = classes.find((c) => c.id === id)?.suggested_food;
    onChange({ class_id: id, food_code: suggested ?? "" });
  };

  if (draft.removed) {
    return (
      <li className="flex items-center justify-between px-5 py-3 text-sm text-muted-foreground">
        <span className="line-through">{portion?.name_fr ?? "Aliment ajouté"}</span>
        <button className="font-semibold text-foreground underline" onClick={() => onChange({ removed: false })}>
          Annuler
        </button>
      </li>
    );
  }

  return (
    <li className="flex flex-col gap-3 px-5 py-4">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="font-semibold">
            {portion?.name_fr ?? classes.find((c) => c.id === draft.class_id)?.name_fr ?? "Aliment"}
            {portion?.score != null && (
              <span className="ml-2 text-xs font-medium text-muted-foreground">{Math.round(portion.score * 100)} %</span>
            )}
          </p>
          <div className="mt-1 flex flex-wrap gap-1.5 text-xs">
            {portion?.needs_review && <span className="rounded-full bg-amber-100 px-2 py-0.5 font-semibold text-amber-900 dark:bg-amber-500/15 dark:text-amber-300">À vérifier</span>}
            {draft.manual && <span className="rounded-full bg-muted px-2 py-0.5">Ajouté à la main</span>}
            {portion?.weight_source === "estimated" || portion?.weight_source === "foodcnn_area_share" ? (
              <span className="rounded-full bg-muted px-2 py-0.5">Poids estimé par l&apos;IA</span>
            ) : null}
            {portion?.status === "missing_weight" && <span className="rounded-full bg-red-100 px-2 py-0.5 text-red-800 dark:bg-red-500/15 dark:text-red-300">Poids manquant</span>}
            {portion?.status === "missing_reference" && <span className="rounded-full bg-red-100 px-2 py-0.5 text-red-800 dark:bg-red-500/15 dark:text-red-300">Aliment Ciqual à choisir</span>}
          </div>
        </div>
        <div className="flex items-center gap-2">
          {portion?.nutrients && (
            <span className="font-display text-lg font-bold tabular-nums">{Math.round(portion.nutrients.kcal)} kcal</span>
          )}
          <button
            onClick={() => onChange({ removed: true })}
            className="rounded-full p-2 text-muted-foreground hover:bg-muted hover:text-destructive"
            aria-label="Retirer cet aliment"
          >
            {draft.manual ? <Trash2 className="h-4 w-4" /> : <X className="h-4 w-4" />}
          </button>
        </div>
      </div>

      {alternatives.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5 text-xs">
          <span className="text-muted-foreground">Ou peut-être :</span>
          {alternatives.slice(0, 4).map((alt) => (
            <button
              key={alt.class_id}
              onClick={() => pickClass(alt.class_id)}
              className={cn(
                "rounded-full border px-2.5 py-1",
                draft.class_id === alt.class_id ? "border-ink-900 bg-ink-900 text-white dark:border-lime-400 dark:bg-lime-400 dark:text-ink-900" : "border-input hover:bg-muted"
              )}
            >
              {alt.name_fr} · {Math.round(alt.score * 100)} %
            </button>
          ))}
        </div>
      )}

      <div className="grid gap-2 sm:grid-cols-[1fr_1.4fr_110px]">
        <select
          value={draft.class_id}
          onChange={(e) => pickClass(Number(e.target.value))}
          className="h-10 rounded-xl border border-input bg-card px-3 text-sm"
          aria-label="Aliment reconnu"
        >
          {!classes.some((c) => c.id === draft.class_id) && <option value={draft.class_id}>{portion?.name_fr}</option>}
          {classes.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name_fr}
            </option>
          ))}
        </select>
        <select
          value={draft.food_code}
          onChange={(e) => onChange({ food_code: e.target.value })}
          className="h-10 rounded-xl border border-input bg-card px-3 text-sm"
          aria-label="Référence Ciqual"
        >
          <option value="">Référence Ciqual…</option>
          {foods.map((f) => (
            <option key={f.code} value={f.code}>
              {f.label}
            </option>
          ))}
        </select>
        <label className="relative">
          <input
            inputMode="decimal"
            value={draft.grams}
            onChange={(e) => onChange({ grams: e.target.value })}
            placeholder="Poids"
            className="h-10 w-full rounded-xl border border-input bg-card pl-3 pr-8 text-sm tabular-nums"
            aria-label="Poids en grammes"
          />
          <span className="absolute right-3 top-1/2 -translate-y-1/2 text-xs text-muted-foreground">g</span>
        </label>
      </div>
    </li>
  );
}

function ManualCalculator({
  foods,
  mealType,
  setMealType,
  onSaved,
}: {
  foods: Catalog["foods"];
  mealType: MealType;
  setMealType: (t: MealType) => void;
  onSaved: () => void;
}) {
  const [rows, setRows] = React.useState<ManualDraft[]>([{ id: 1, name: "", food_code: "", grams: "" }]);
  const [result, setResult] = React.useState<ManualResult | null>(null);
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  const update = (id: number, patch: Partial<ManualDraft>) => {
    setRows((all) => all.map((r) => (r.id === id ? { ...r, ...patch } : r)));
    setResult(null);
  };

  const calculate = async () => {
    const entries = rows
      .filter((r) => r.food_code || r.name.trim())
      .map((r) => ({
        name: r.name.trim() || foods.find((f) => f.code === r.food_code)?.label || "Aliment",
        food_code: r.food_code || null,
        grams: parseGrams(r.grams),
      }));
    if (!entries.length) {
      setError("Ajoutez au moins un aliment.");
      return null;
    }
    setBusy(true);
    setError(null);
    try {
      const res = await mealDetectionService.manual(entries);
      setResult(res);
      return res;
    } catch (e) {
      setError((e as Error).message);
      return null;
    } finally {
      setBusy(false);
    }
  };

  const save = async () => {
    const res = result ?? (await calculate());
    if (!res) return;
    const items = res.rows
      .filter((r) => r.status === "calculated" && r.nutrients)
      .map((r) => ({
        name: r.reference_label || r.name,
        calories: round(r.nutrients!.kcal),
        protein: round(r.nutrients!.protein_g),
        carbs: round(r.nutrients!.carbs_g),
        fat: round(r.nutrients!.fat_g),
        quantityInGrams: Math.round(r.grams ?? 0),
      }));
    if (!items.length) {
      setError("Choisissez une référence Ciqual et un poids pour chaque aliment.");
      return;
    }
    await nutritionApiService.saveMeal({ date: todayIso(), mealType, items });
    onSaved();
  };

  return (
    <section className="flex flex-col gap-4">
      <div className="rounded-3xl border border-border bg-card">
        <div className="border-b border-border px-5 py-4">
          <h2 className="font-display text-lg font-bold">Calcul manuel</h2>
          <p className="text-sm text-muted-foreground">Choisissez les aliments dans la table Ciqual et indiquez leur poids.</p>
        </div>
        <ul className="divide-y divide-border">
          {rows.map((row, index) => {
            const computed = result?.rows[index];
            return (
              <li key={row.id} className="grid items-center gap-2 px-5 py-3 sm:grid-cols-[1.6fr_110px_110px_40px]">
                <select
                  value={row.food_code}
                  onChange={(e) => update(row.id, { food_code: e.target.value })}
                  className="h-10 rounded-xl border border-input bg-card px-3 text-sm"
                  aria-label="Aliment"
                  disabled={!foods.length}
                >
                  <option value="">{foods.length ? "Choisir un aliment…" : "Catalogue indisponible"}</option>
                  {foods.map((f) => (
                    <option key={f.code} value={f.code}>
                      {f.label}
                    </option>
                  ))}
                </select>
                <label className="relative">
                  <input
                    inputMode="decimal"
                    value={row.grams}
                    onChange={(e) => update(row.id, { grams: e.target.value })}
                    placeholder="Poids"
                    className="h-10 w-full rounded-xl border border-input bg-card pl-3 pr-8 text-sm tabular-nums"
                    aria-label="Poids en grammes"
                  />
                  <span className="absolute right-3 top-1/2 -translate-y-1/2 text-xs text-muted-foreground">g</span>
                </label>
                <span className="text-right font-display font-bold tabular-nums">
                  {computed?.nutrients ? `${Math.round(computed.nutrients.kcal)} kcal` : "—"}
                </span>
                <button
                  onClick={() => {
                    setRows((all) => (all.length > 1 ? all.filter((r) => r.id !== row.id) : all));
                    setResult(null);
                  }}
                  className="rounded-full p-2 text-muted-foreground hover:bg-muted hover:text-destructive"
                  aria-label="Retirer cet aliment"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </li>
            );
          })}
        </ul>
        <div className="flex flex-wrap gap-2 border-t border-border px-5 py-4">
          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              setRows((all) => [...all, { id: Date.now(), name: "", food_code: "", grams: "" }]);
              setResult(null);
            }}
            disabled={rows.length >= 40}
          >
            <Plus className="mr-1 h-4 w-4" />
            Ajouter un aliment
          </Button>
          <Button variant="outline" size="sm" onClick={() => void calculate()} disabled={busy}>
            <Calculator className="mr-1 h-4 w-4" />
            Calculer
          </Button>
        </div>
      </div>
      {error && <p className="text-sm font-medium text-destructive">{error}</p>}
      <TotalsBar totals={result?.totals ?? null} stale={!result}>
        <select
          value={mealType}
          onChange={(e) => setMealType(e.target.value as MealType)}
          className="h-11 rounded-full border border-ink-700 bg-ink-800 px-4 text-sm text-white"
          aria-label="Type de repas"
        >
          {MEAL_TYPES.map((t) => (
            <option key={t.value} value={t.value}>
              {t.label}
            </option>
          ))}
        </select>
        <Button variant="secondary" onClick={() => void save()} disabled={busy}>
          <Check className="mr-2 h-4 w-4" />
          Enregistrer
        </Button>
      </TotalsBar>
    </section>
  );
}

function TotalsBar({ totals, stale, children }: { totals: Nutrients | null; stale: boolean; children: React.ReactNode }) {
  const items: [string, number | undefined, string][] = [
    ["Calories", totals?.kcal, "kcal"],
    ["Protéines", totals?.protein_g, "g"],
    ["Glucides", totals?.carbs_g, "g"],
    ["Lipides", totals?.fat_g, "g"],
  ];
  return (
    <div className="flex flex-col gap-4 rounded-3xl surface-ink p-5 sm:flex-row sm:items-center sm:justify-between">
      <div className={cn("grid grid-cols-4 gap-4 transition-opacity", stale && "opacity-50")}>
        {items.map(([label, value, unit]) => (
          <div key={label}>
            <p className="text-xs text-ink-300">{label}</p>
            <p className="font-display text-xl font-bold tabular-nums sm:text-2xl">
              {value != null ? Math.round(value) : "—"}
              <span className="ml-0.5 text-xs font-normal text-ink-400">{unit}</span>
            </p>
          </div>
        ))}
      </div>
      <div className="flex flex-wrap items-center gap-2">{children}</div>
    </div>
  );
}

function StatusBadge({ status }: { status: Analysis["status"] }) {
  const map = {
    complete: ["Calcul complet", "bg-lime-400 text-ink-900"],
    partial: ["Calcul partiel", "bg-amber-100 text-amber-900 dark:bg-amber-500/15 dark:text-amber-300"],
    uncertain: ["À vérifier", "bg-amber-100 text-amber-900 dark:bg-amber-500/15 dark:text-amber-300"],
  } as const;
  const [label, style] = map[status] ?? map.uncertain;
  return <span className={cn("rounded-full px-3 py-1 text-xs font-semibold", style)}>{label}</span>;
}

function Chip({ children }: { children: React.ReactNode }) {
  return <span className="rounded-full bg-muted px-3 py-1.5 font-medium">{children}</span>;
}

function Notice({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div role="alert" className="flex items-start gap-3 rounded-2xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-900 dark:border-amber-500/40 dark:bg-amber-500/10 dark:text-amber-200">
      <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0" />
      <div>
        <p className="font-semibold">{title}</p>
        <div className="mt-1">{children}</div>
      </div>
    </div>
  );
}
