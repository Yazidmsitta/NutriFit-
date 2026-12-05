"use client";

import React, { useState } from "react";
import Image from "next/image";
import {
  Info,
  Trash2,
  Plus,
  RefreshCw,
  Check,
  Search,
  Sparkles,
  ArrowRight,
  AlertTriangle,
} from "lucide-react";
import { FoodDetection, FoodItemReference } from "@/types";
import { MacroRing } from "@/components/ui/macro-ring";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { nutritionApiService } from "@/services/nutrition";
import { cn } from "@/lib/utils";

export interface MealResultsStepProps {
  imagePreviewUrl: string;
  initialDetections: FoodDetection[];
  onValidateMeal: (items: FoodDetection[]) => Promise<void>;
  onReset: () => void;
  isValidating?: boolean;
}

export function MealResultsStep({
  imagePreviewUrl,
  initialDetections,
  onValidateMeal,
  onReset,
  isValidating,
}: MealResultsStepProps) {
  const [detections, setDetections] = useState<FoodDetection[]>(initialDetections);
  const [activeDetectionId, setActiveDetectionId] = useState<string | null>(null);

  // Modal / état d'ajout ou changement d'aliment
  const [editingIndex, setEditingIndex] = useState<number | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState<FoodItemReference[]>([]);
  const [isSearching, setIsSearching] = useState(false);
  const [showAddManual, setShowAddManual] = useState(false);

  // Recalcul des macros d'un aliment selon la quantité en grammes
  const updateGrams = (index: number, newGrams: number) => {
    const validGrams = Math.max(newGrams, 0);
    setDetections((prev) => {
      const updated = [...prev];
      const item = updated[index];
      const ratio = validGrams / 100;

      const baseKcal = item.kcalPer100g || (item.kcal / (item.grams || 1)) * 100;
      const baseProtein = item.proteinPer100g || (item.protein / (item.grams || 1)) * 100;
      const baseCarbs = item.carbsPer100g || (item.carbs / (item.grams || 1)) * 100;
      const baseFat = item.fatPer100g || (item.fat / (item.grams || 1)) * 100;

      updated[index] = {
        ...item,
        grams: validGrams,
        kcal: Math.round(baseKcal * ratio),
        protein: Math.round(baseProtein * ratio * 10) / 10,
        carbs: Math.round(baseCarbs * ratio * 10) / 10,
        fat: Math.round(baseFat * ratio * 10) / 10,
      };
      return updated;
    });
  };

  const removeFood = (index: number) => {
    setDetections((prev) => prev.filter((_, i) => i !== index));
  };

  // Remplacement d'un aliment détecté par un autre via recherche
  const handleSearch = async (query: string) => {
    setSearchQuery(query);
    if (!query) {
      setSearchResults([]);
      return;
    }
    setIsSearching(true);
    const results = await nutritionApiService.searchFoods(query);
    setSearchResults(results);
    setIsSearching(false);
  };

  const selectFoodReplacement = (foodRef: FoodItemReference) => {
    if (editingIndex !== null) {
      setDetections((prev) => {
        const updated = [...prev];
        const current = updated[editingIndex];
        const ratio = current.grams / 100;

        updated[editingIndex] = {
          ...current,
          foodId: foodRef.id,
          name: foodRef.name,
          kcalPer100g: foodRef.kcalPer100g,
          proteinPer100g: foodRef.proteinPer100g,
          carbsPer100g: foodRef.carbsPer100g,
          fatPer100g: foodRef.fatPer100g,
          kcal: Math.round(foodRef.kcalPer100g * ratio),
          protein: Math.round(foodRef.proteinPer100g * ratio * 10) / 10,
          carbs: Math.round(foodRef.carbsPer100g * ratio * 10) / 10,
          fat: Math.round(foodRef.fatPer100g * ratio * 10) / 10,
        };
        return updated;
      });
      setEditingIndex(null);
      setSearchQuery("");
      setSearchResults([]);
    } else if (showAddManual) {
      // Ajout manuel
      const grams = 100;
      const ratio = 1;
      const newDet: FoodDetection = {
        foodId: foodRef.id,
        name: foodRef.name,
        confidence: 1.0,
        bbox: [20 + detections.length * 5, 20 + detections.length * 5, 25, 25],
        grams,
        kcalPer100g: foodRef.kcalPer100g,
        proteinPer100g: foodRef.proteinPer100g,
        carbsPer100g: foodRef.carbsPer100g,
        fatPer100g: foodRef.fatPer100g,
        kcal: Math.round(foodRef.kcalPer100g * ratio),
        protein: Math.round(foodRef.proteinPer100g * ratio * 10) / 10,
        carbs: Math.round(foodRef.carbsPer100g * ratio * 10) / 10,
        fat: Math.round(foodRef.fatPer100g * ratio * 10) / 10,
      };
      setDetections((prev) => [...prev, newDet]);
      setShowAddManual(false);
      setSearchQuery("");
      setSearchResults([]);
    }
  };

  // Calcul totaux
  const totalKcal = detections.reduce((acc, curr) => acc + curr.kcal, 0);
  const totalProtein = Math.round(detections.reduce((acc, curr) => acc + curr.protein, 0) * 10) / 10;
  const totalCarbs = Math.round(detections.reduce((acc, curr) => acc + curr.carbs, 0) * 10) / 10;
  const totalFat = Math.round(detections.reduce((acc, curr) => acc + curr.fat, 0) * 10) / 10;

  // Couleurs pour les bounding boxes
  const boxColors = [
    { border: "border-nutrition", bg: "bg-nutrition/20", label: "bg-nutrition text-white" },
    { border: "border-gym", bg: "bg-gym/20", label: "bg-gym text-white" },
    { border: "border-coach", bg: "bg-coach/20", label: "bg-coach text-white" },
    { border: "border-amber-500", bg: "bg-amber-500/20", label: "bg-amber-500 text-white" },
  ];

  return (
    <div className="space-y-6 animate-in fade-in-50 duration-300">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
        {/* ======================================================== */}
        {/* 1. LEFT: Photo with Bounding Box Overlay                */}
        {/* ======================================================== */}
        <div className="lg:col-span-6 space-y-4">
          <div
            className="relative h-80 sm:h-96 w-full rounded-2xl overflow-hidden border border-border shadow-md bg-muted"
            data-testid="meal-results-overlay-container"
          >
            <Image
              src={imagePreviewUrl}
              alt="Repas scanné par IA"
              fill
              className="object-cover"
              sizes="(max-width: 1024px) 100vw, 600px"
            />

            {/* Bounding boxes overlay */}
            {detections.map((item, idx) => {
              const color = boxColors[idx % boxColors.length];
              const isHovered = activeDetectionId === item.foodId;
              const [x, y, w, h] = item.bbox;

              return (
                <div
                  key={item.foodId || idx}
                  onMouseEnter={() => setActiveDetectionId(item.foodId)}
                  onMouseLeave={() => setActiveDetectionId(null)}
                  className={cn(
                    "absolute border-2 rounded-lg transition-all duration-200 pointer-events-auto cursor-pointer",
                    color.border,
                    color.bg,
                    isHovered && "ring-2 ring-white scale-[1.02] shadow-lg"
                  )}
                  style={{
                    left: `${x}%`,
                    top: `${y}%`,
                    width: `${w}%`,
                    height: `${h}%`,
                  }}
                  data-testid={`bbox-${idx}`}
                >
                  <span
                    className={cn(
                      "absolute -top-3 left-1 px-2 py-0.5 rounded text-[10px] font-bold shadow tracking-wide",
                      color.label
                    )}
                  >
                    {item.name} · {Math.round(item.confidence * 100)}%
                  </span>
                </div>
              );
            })}
          </div>

          {/* Banner: Estimation approximative */}
          <div
            className="flex items-center gap-2.5 rounded-xl border border-gym/20 bg-gym/5 p-3.5 text-xs text-muted-foreground"
            data-testid="meal-estimation-banner"
          >
            <Info className="h-4 w-4 text-gym shrink-0" />
            <span>
              <strong>Estimation approximative :</strong> Les volumes sont évalués par IA. Vous
              pouvez ajuster les grammes ou remplacer un aliment à droite avant validation.
            </span>
          </div>
        </div>

        {/* ======================================================== */}
        {/* 2. RIGHT: Editable Food List & Totals                    */}
        {/* ======================================================== */}
        <div className="lg:col-span-6 space-y-5">
          <div className="rounded-2xl border border-border bg-card p-6 shadow-sm space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-border/40">
              <h2 className="text-base font-bold text-foreground">Aliments détectés</h2>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => {
                  setShowAddManual(true);
                  setEditingIndex(null);
                  handleSearch("");
                }}
                className="text-xs text-nutrition hover:text-nutrition font-bold gap-1"
                data-testid="meal-add-food-button"
              >
                <Plus className="h-3.5 w-3.5" />
                <span>Ajouter un aliment</span>
              </Button>
            </div>

            {/* List */}
            {detections.length === 0 ? (
              <div className="text-center py-6 text-xs text-muted-foreground">
                <AlertTriangle className="h-6 w-6 text-amber-500 mx-auto mb-2" />
                <span>Aucun aliment conservé. Veuillez ajouter un aliment manuellement.</span>
              </div>
            ) : (
              <div className="space-y-3">
                {detections.map((item, idx) => (
                  <div
                    key={item.foodId || idx}
                    onMouseEnter={() => setActiveDetectionId(item.foodId)}
                    onMouseLeave={() => setActiveDetectionId(null)}
                    className={cn(
                      "flex items-center justify-between gap-3 p-3.5 rounded-xl border transition-all",
                      activeDetectionId === item.foodId
                        ? "border-nutrition bg-nutrition/5 shadow-sm"
                        : "border-border/60 bg-muted/40 hover:bg-muted/70"
                    )}
                    data-testid={`meal-item-row-${idx}`}
                  >
                    <div className="space-y-1 flex-1 min-w-0">
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => {
                            setEditingIndex(idx);
                            setShowAddManual(false);
                            handleSearch("");
                          }}
                          className="font-bold text-sm text-foreground hover:text-nutrition transition-colors text-left truncate flex items-center gap-1.5"
                          title="Cliquer pour remplacer"
                        >
                          <span className="truncate">{item.name}</span>
                          <span className="text-[10px] text-muted-foreground font-normal">
                            (changer)
                          </span>
                        </button>
                      </div>
                      <div className="text-xs text-muted-foreground tabular-nums">
                        <span className="font-semibold text-foreground">{item.kcal} kcal</span> ·{" "}
                        {item.protein}g P · {item.carbs}g G · {item.fat}g L
                      </div>
                    </div>

                    <div className="flex items-center gap-2 shrink-0">
                      <div className="flex items-center gap-1">
                        <input
                          type="number"
                          value={item.grams}
                          min={0}
                          max={2000}
                          onChange={(e) => updateGrams(idx, Number(e.target.value))}
                          className="w-16 rounded-lg border border-input bg-background px-2 py-1 text-center text-xs font-bold tabular-nums focus:outline-none focus:ring-1 focus:ring-nutrition"
                          data-testid={`meal-grams-input-${idx}`}
                        />
                        <span className="text-xs text-muted-foreground">g</span>
                      </div>

                      <button
                        type="button"
                        onClick={() => removeFood(idx)}
                        className="p-1.5 text-muted-foreground hover:text-destructive transition-colors rounded-lg"
                        title="Supprimer cet aliment"
                        aria-label="Supprimer cet aliment"
                        data-testid={`meal-delete-food-${idx}`}
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Total Macros Display */}
          <div className="rounded-2xl border border-border bg-card p-6 shadow-sm">
            <h3 className="text-xs font-bold text-foreground uppercase tracking-wider mb-4">
              Total du repas
            </h3>
            <div className="flex flex-wrap items-center justify-around gap-4">
              <MacroRing
                label="Calories"
                current={totalKcal}
                target={800}
                unit="kcal"
                color="#F59E0B"
                size={100}
              />
              <MacroRing
                label="Protéines"
                current={Math.round(totalProtein)}
                target={40}
                unit="g"
                color="#16A34A"
                size={100}
              />
              <MacroRing
                label="Glucides"
                current={Math.round(totalCarbs)}
                target={70}
                unit="g"
                color="#0B5ED7"
                size={100}
              />
              <MacroRing
                label="Lipides"
                current={Math.round(totalFat)}
                target={25}
                unit="g"
                color="#6D28D9"
                size={100}
              />
            </div>
          </div>

          {/* Action buttons */}
          <div className="flex items-center justify-end gap-3 pt-2">
            <Button
              type="button"
              variant="outline"
              onClick={onReset}
              className="gap-2 text-xs"
              data-testid="meal-restart-button"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              <span>Recommencer</span>
            </Button>

            <Button
              type="button"
              variant="nutrition"
              size="lg"
              onClick={() => onValidateMeal(detections)}
              disabled={detections.length === 0}
              isLoading={isValidating}
              className="gap-2 text-sm font-bold shadow-lg"
              data-testid="meal-validate-button"
            >
              <span>Valider et ajouter au journal</span>
              <ArrowRight className="h-4 w-4" />
            </Button>
          </div>
        </div>
      </div>

      {/* ======================================================== */}
      {/* 3. MODAL: Search & Select Replacement / Manual Add      */}
      {/* ======================================================== */}
      {(editingIndex !== null || showAddManual) && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm animate-in fade-in"
          role="dialog"
          aria-modal="true"
        >
          <div className="w-full max-w-md rounded-2xl border border-border bg-card p-6 shadow-2xl space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="font-bold text-base text-foreground">
                {editingIndex !== null ? "Remplacer l'aliment" : "Ajouter un aliment"}
              </h3>
              <button
                type="button"
                onClick={() => {
                  setEditingIndex(null);
                  setShowAddManual(false);
                }}
                className="text-xs text-muted-foreground hover:text-foreground"
              >
                Fermer
              </button>
            </div>

            <div className="relative">
              <Search className="absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
              <Input
                value={searchQuery}
                onChange={(e) => handleSearch(e.target.value)}
                placeholder="Tapez un ingrédient (ex : Poulet, Saumon, Riz...)"
                className="pl-9 text-sm"
                autoFocus
                data-testid="meal-food-search-input"
              />
            </div>

            <div className="max-h-60 overflow-y-auto divide-y divide-border/40">
              {isSearching ? (
                <div className="text-center py-4 text-xs text-muted-foreground">
                  Recherche dans la base alimentaire...
                </div>
              ) : searchResults.length === 0 ? (
                <div className="text-center py-4 text-xs text-muted-foreground">
                  Aucun aliment correspondant trouvé.
                </div>
              ) : (
                searchResults.map((food) => (
                  <button
                    key={food.id}
                    type="button"
                    onClick={() => selectFoodReplacement(food)}
                    className="w-full p-2.5 text-left hover:bg-muted/60 transition-colors flex items-center justify-between text-xs"
                    data-testid={`select-food-${food.id}`}
                  >
                    <div>
                      <p className="font-semibold text-foreground">{food.name}</p>
                      <p className="text-muted-foreground text-[11px]">
                        {food.kcalPer100g} kcal / 100g · {food.proteinPer100g}g P ·{" "}
                        {food.carbsPer100g}g G · {food.fatPer100g}g L
                      </p>
                    </div>
                    <Check className="h-4 w-4 text-nutrition opacity-0 hover:opacity-100" />
                  </button>
                ))
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

