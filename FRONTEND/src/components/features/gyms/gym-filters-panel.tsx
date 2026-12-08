"use client";

import React, { useState } from "react";
import {
  Search,
  Navigation,
  SlidersHorizontal,
  RotateCcw,
  Sparkles,
  Check,
  Star,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { GymFilters } from "@/services/gyms";
import { cn } from "@/lib/utils";

export interface GymFiltersPanelProps {
  filters: GymFilters;
  onFilterChange: (filters: Partial<GymFilters>) => void;
  onReset: () => void;
  isLocating?: boolean;
  onLocateMe: () => void;
  className?: string;
}

const availableAmenities = [
  "Musculation",
  "Cardio",
  "Piscine",
  "Sauna",
  "CrossFit",
  "Cours collectifs",
  "Coaching perso",
];

export function GymFiltersPanel({
  filters,
  onFilterChange,
  onReset,
  isLocating,
  onLocateMe,
  className,
}: GymFiltersPanelProps) {
  const [cityInput, setCityInput] = useState(filters.city || "");

  // Soumission ou debounce sur la ville
  const handleCitySubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onFilterChange({ city: cityInput });
  };

  return (
    <div className={cn("space-y-6", className)}>
      {/* 1. Recherche par Ville / Nom */}
      <form onSubmit={handleCitySubmit} className="space-y-2">
        <label className="text-xs font-bold text-foreground uppercase tracking-wider">
          Ville ou nom
        </label>
        <div className="relative">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-muted-foreground pointer-events-none" />
          <Input
            value={cityInput}
            onChange={(e) => {
              setCityInput(e.target.value);
              // Optionnel : auto-filtre quand vidé
              if (e.target.value === "") onFilterChange({ city: "" });
            }}
            placeholder="Ex : Paris, Lyon, Bastille..."
            className="pl-9 pr-16 text-sm"
            data-testid="gyms-filter-city-input"
          />
          <Button
            type="submit"
            size="sm"
            variant="ghost"
            className="absolute right-1 top-1 h-7 text-xs text-gym font-semibold"
          >
            OK
          </Button>
        </div>
      </form>

      {/* 2. Bouton "Autour de moi" */}
      <div>
        <Button
          type="button"
          variant="outline"
          onClick={onLocateMe}
          isLoading={isLocating}
          className="w-full justify-center gap-2 border-gym/40 text-gym hover:bg-gym/10 hover:text-gym font-medium text-xs h-9"
          data-testid="gyms-filter-locate-button"
        >
          <Navigation className="h-4 w-4" />
          <span>Autour de moi (Géolocalisation)</span>
        </Button>
      </div>

      {/* 3. Slider Prix Max */}
      <div className="space-y-2">
        <div className="flex items-center justify-between text-xs font-bold">
          <span className="uppercase tracking-wider text-foreground">Budget max</span>
          <span className="text-gym font-extrabold tabular-nums">
            {filters.maxPrice ? `${filters.maxPrice}€ / mois` : "Tous les prix"}
          </span>
        </div>
        <input
          type="range"
          min="15"
          max="120"
          step="5"
          value={filters.maxPrice || 120}
          onChange={(e) =>
            onFilterChange({
              maxPrice: Number(e.target.value) === 120 ? undefined : Number(e.target.value),
            })
          }
          className="w-full accent-gym cursor-pointer h-2 bg-muted rounded-lg"
          data-testid="gyms-filter-price-slider"
        />
        <div className="flex justify-between text-[10px] text-muted-foreground">
          <span>15€</span>
          <span>50€</span>
          <span>120€+</span>
        </div>
      </div>

      {/* 4. Note minimale */}
      <div className="space-y-2">
        <label className="text-xs font-bold text-foreground uppercase tracking-wider">
          Note minimale
        </label>
        <div className="grid grid-cols-4 gap-1.5">
          {[0, 3, 4, 4.5].map((rating) => {
            const isSelected = (filters.minRating || 0) === rating;
            return (
              <button
                key={rating}
                type="button"
                onClick={() => onFilterChange({ minRating: rating === 0 ? undefined : rating })}
                data-testid={`gyms-filter-rating-${rating}`}
                className={cn(
                  "flex items-center justify-center gap-1 py-1.5 px-2 rounded-lg text-xs font-semibold border transition-all",
                  isSelected
                    ? "bg-gym text-white border-gym shadow-sm"
                    : "bg-card border-border hover:border-gym/40 text-muted-foreground hover:text-foreground"
                )}
              >
                <span>{rating === 0 ? "Tous" : `${rating}+`}</span>
                {rating > 0 && <Star className="h-3 w-3 fill-current" />}
              </button>
            );
          })}
        </div>
      </div>

      {/* 5. Équipements & Prestations */}
      <div className="space-y-2">
        <label className="text-xs font-bold text-foreground uppercase tracking-wider">
          Équipements & Services
        </label>
        <div className="flex flex-wrap gap-1.5">
          {availableAmenities.map((amenity) => {
            const isSelected = filters.equipment === amenity;
            return (
              <button
                key={amenity}
                type="button"
                onClick={() =>
                  onFilterChange({ equipment: isSelected ? undefined : amenity })
                }
                data-testid={`gyms-filter-equipment-${amenity.toLowerCase().replace(/\s+/g, "-")}`}
                className={cn(
                  "px-2.5 py-1 rounded-full text-xs font-medium border transition-all flex items-center gap-1",
                  isSelected
                    ? "bg-gym/15 border-gym text-gym font-semibold"
                    : "bg-muted/50 border-transparent hover:border-border text-muted-foreground"
                )}
              >
                {isSelected && <Check className="h-3 w-3 text-gym" />}
                <span>{amenity}</span>
              </button>
            );
          })}
        </div>
      </div>

      {/* 6. Ouvert maintenant */}
      <div className="pt-2 border-t border-border/40">
        <label className="flex items-center gap-2.5 cursor-pointer text-xs font-medium text-foreground">
          <input
            type="checkbox"
            checked={!!filters.openNow}
            onChange={(e) => onFilterChange({ openNow: e.target.checked ? true : undefined })}
            className="rounded border-border text-gym focus:ring-gym h-4 w-4"
            data-testid="gyms-filter-open-now-checkbox"
          />
          <span>Ouvert actuellement</span>
        </label>
      </div>

      {/* 7. Reset Filters */}
      <div className="pt-4 border-t border-border/40">
        <Button
          type="button"
          variant="ghost"
          size="sm"
          onClick={() => {
            setCityInput("");
            onReset();
          }}
          className="w-full justify-center gap-1.5 text-xs text-muted-foreground hover:text-foreground"
          data-testid="gyms-filter-reset-button"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          <span>Réinitialiser tous les filtres</span>
        </Button>
      </div>
    </div>
  );
}

