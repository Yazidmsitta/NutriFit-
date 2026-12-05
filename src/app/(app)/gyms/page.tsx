"use client";

import React, { Suspense, useState, useTransition, useMemo } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import dynamic from "next/dynamic";
import { useQuery } from "@tanstack/react-query";
import {
  MapPin,
  List,
  Map as MapIcon,
  SlidersHorizontal,
  X,
  ArrowUpDown,
  AlertTriangle,
  RotateCcw,
} from "lucide-react";

import { PageHeader } from "@/components/ui/page-header";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/empty-state";
import { GymCard } from "@/components/features/gyms/gym-card";
import { GymFiltersPanel } from "@/components/features/gyms/gym-filters-panel";
import { gymsApiService, GymFilters } from "@/services/gyms";
import { Gym } from "@/types";
import { useToast } from "@/components/ui/toast";
import { cn } from "@/lib/utils";

// Chargement dynamique de la carte Leaflet avec ssr: false
const GymsMap = dynamic(
  () => import("@/components/features/gyms/gyms-map"),
  {
    ssr: false,
    loading: () => (
      <div className="h-full min-h-[400px] w-full rounded-2xl border border-border bg-muted/40 flex flex-col items-center justify-center p-6 text-muted-foreground animate-pulse">
        <MapIcon className="h-10 w-10 mb-2 opacity-50" />
        <span className="text-xs font-medium">Chargement de la carte interactive OpenStreetMap...</span>
      </div>
    ),
  }
);

function GymsContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { showToast } = useToast();
  const [, startTransition] = useTransition();

  // Mode mobile: Liste ou Carte
  const [mobileView, setMobileView] = useState<"list" | "map">("list");
  // Bottom sheet mobile pour les filtres
  const [isFilterSheetOpen, setIsFilterSheetOpen] = useState(false);
  // Salle sélectionnée/survolée pour synchroniser carte et liste
  const [selectedGymId, setSelectedGymId] = useState<string | null>(null);
  // Position géolocalisée utilisateur
  const [userLocation, setUserLocation] = useState<{ lat: number; lng: number } | null>(null);
  const [isLocating, setIsLocating] = useState(false);

  // Parsing des paramètres de recherche URL pour l'état des filtres
  const filters: GymFilters = useMemo(() => {
    return {
      city: searchParams.get("city") || undefined,
      minPrice: searchParams.get("minPrice") ? Number(searchParams.get("minPrice")) : undefined,
      maxPrice: searchParams.get("maxPrice") ? Number(searchParams.get("maxPrice")) : undefined,
      equipment: searchParams.get("equipment") || undefined,
      minRating: searchParams.get("minRating") ? Number(searchParams.get("minRating")) : undefined,
      openNow: searchParams.get("openNow") === "true" ? true : undefined,
      sort: (searchParams.get("sort") as any) || "rating_desc",
      lat: searchParams.get("lat") ? Number(searchParams.get("lat")) : undefined,
      lng: searchParams.get("lng") ? Number(searchParams.get("lng")) : undefined,
    };
  }, [searchParams]);

  // Synchronisation des filtres dans l'URL (shareable URLs)
  const updateFilters = (newFilters: Partial<GymFilters>) => {
    const updated = { ...filters, ...newFilters };
    const params = new URLSearchParams();

    if (updated.city) params.set("city", updated.city);
    if (updated.minPrice !== undefined) params.set("minPrice", String(updated.minPrice));
    if (updated.maxPrice !== undefined) params.set("maxPrice", String(updated.maxPrice));
    if (updated.equipment) params.set("equipment", updated.equipment);
    if (updated.minRating !== undefined) params.set("minRating", String(updated.minRating));
    if (updated.openNow) params.set("openNow", "true");
    if (updated.sort) params.set("sort", updated.sort);
    if (updated.lat !== undefined && updated.lng !== undefined) {
      params.set("lat", String(updated.lat));
      params.set("lng", String(updated.lng));
    }

    startTransition(() => {
      router.push(`/gyms?${params.toString()}`);
    });
  };

  const resetFilters = () => {
    setUserLocation(null);
    router.push("/gyms");
  };

  // Géolocalisation via l'API HTML5
  const handleLocateMe = () => {
    if (!navigator.geolocation) {
      showToast({
        type: "error",
        title: "Géolocalisation indisponible",
        description: "Votre navigateur ne prend pas en charge la géolocalisation.",
      });
      return;
    }

    setIsLocating(true);
    navigator.geolocation.getCurrentPosition(
      (position) => {
        setIsLocating(false);
        const loc = {
          lat: position.coords.latitude,
          lng: position.coords.longitude,
        };
        setUserLocation(loc);
        updateFilters({ lat: loc.lat, lng: loc.lng, sort: "distance_asc" });
        showToast({
          type: "success",
          title: "Position détectée",
          description: "Affichage des salles les plus proches de vous.",
        });
      },
      (error) => {
        setIsLocating(false);
        showToast({
          type: "error",
          title: "Accès refusé",
          description: "Impossible d'accéder à votre position actuelle.",
        });
      },
      { timeout: 10000, enableHighAccuracy: true }
    );
  };

  // Requête TanStack Query pour les salles
  const {
    data: gyms = [],
    isLoading,
    isError,
    refetch,
  } = useQuery({
    queryKey: ["gyms", filters],
    queryFn: () => gymsApiService.getGyms(filters),
    staleTime: 60 * 1000,
  });

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <PageHeader
        title="Salles de sport partenaires"
        description="Trouvez et réservez votre club idéal parmi des centaines d'établissements vérifiés."
        badge="Partenariats Exclusifs"
        badgeVariant="gym"
        action={
          <div className="flex items-center gap-2">
            {/* Mobile View Toggle */}
            <div className="flex md:hidden rounded-lg border border-border p-0.5 bg-muted">
              <button
                type="button"
                onClick={() => setMobileView("list")}
                className={cn(
                  "p-1.5 rounded-md text-xs font-semibold flex items-center gap-1",
                  mobileView === "list"
                    ? "bg-card text-foreground shadow-sm"
                    : "text-muted-foreground hover:text-foreground"
                )}
                aria-label="Afficher sous forme de liste"
              >
                <List className="h-4 w-4" />
                <span>Liste</span>
              </button>
              <button
                type="button"
                onClick={() => setMobileView("map")}
                className={cn(
                  "p-1.5 rounded-md text-xs font-semibold flex items-center gap-1",
                  mobileView === "map"
                    ? "bg-card text-foreground shadow-sm"
                    : "text-muted-foreground hover:text-foreground"
                )}
                aria-label="Afficher sur la carte"
              >
                <MapIcon className="h-4 w-4" />
                <span>Carte</span>
              </button>
            </div>

            {/* Mobile Filter Button trigger */}
            <Button
              variant="outline"
              size="sm"
              onClick={() => setIsFilterSheetOpen(true)}
              className="md:hidden gap-1.5 text-xs font-medium"
              data-testid="gyms-mobile-filter-button"
            >
              <SlidersHorizontal className="h-3.5 w-3.5" />
              <span>Filtres</span>
            </Button>
          </div>
        }
      />

      {/* Main Split Layout : Left Filters (Desktop) + Results / Map */}
      <div className="grid grid-cols-1 md:grid-cols-12 gap-6 items-start">
        {/* ========================================================= */}
        {/* 1. DESKTOP FILTERS PANEL (Left - Col 3)                   */}
        {/* ========================================================= */}
        <aside className="hidden md:block md:col-span-4 lg:col-span-3 rounded-2xl border border-border bg-card p-5 shadow-sm sticky top-24">
          <div className="flex items-center justify-between pb-4 mb-4 border-b border-border/40">
            <span className="font-bold text-sm text-foreground flex items-center gap-2">
              <SlidersHorizontal className="h-4 w-4 text-gym" />
              <span>Filtres de recherche</span>
            </span>
          </div>

          <GymFiltersPanel
            filters={filters}
            onFilterChange={updateFilters}
            onReset={resetFilters}
            isLocating={isLocating}
            onLocateMe={handleLocateMe}
          />
        </aside>

        {/* ========================================================= */}
        {/* 2. RESULTS & MAP CONTAINER (Col 8 / 9)                     */}
        {/* ========================================================= */}
        <main className="col-span-1 md:col-span-8 lg:col-span-9 space-y-4">
          {/* Top Sort Bar */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border/60 bg-card p-3 shadow-sm">
            <div className="text-xs text-muted-foreground font-medium">
              <span className="font-bold text-foreground tabular-nums">{gyms.length}</span>{" "}
              résultat{gyms.length > 1 ? "s" : ""} trouvé{gyms.length > 1 ? "s" : ""}
            </div>

            <div className="flex items-center gap-2">
              <ArrowUpDown className="h-3.5 w-3.5 text-muted-foreground" />
              <span className="text-xs font-medium text-muted-foreground hidden sm:inline">
                Trier par :
              </span>
              <select
                value={filters.sort || "rating_desc"}
                onChange={(e) => updateFilters({ sort: e.target.value as any })}
                className="text-xs font-semibold rounded-md border border-border bg-background px-2.5 py-1 text-foreground focus:outline-none focus:ring-1 focus:ring-gym"
                data-testid="gyms-sort-select"
              >
                <option value="rating_desc">Meilleures notes d&apos;abord</option>
                <option value="price_asc">Prix croissant (Économique)</option>
                <option value="price_desc">Prix décroissant</option>
                <option value="distance_asc">Distance (Plus proche)</option>
              </select>
            </div>
          </div>

          {/* Error State */}
          {isError && (
            <div className="rounded-2xl border border-destructive/30 bg-destructive/10 p-6 text-center space-y-3">
              <AlertTriangle className="h-8 w-8 text-destructive mx-auto" />
              <h3 className="font-bold text-sm text-foreground">Erreur de chargement des salles</h3>
              <p className="text-xs text-muted-foreground max-w-md mx-auto">
                Impossible de communiquer avec le service des salles de sport. Veuillez vérifier votre
                connexion ou réessayer.
              </p>
              <Button
                variant="outline"
                size="sm"
                onClick={() => refetch()}
                className="gap-2"
                data-testid="gyms-retry-button"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                <span>Réessayer</span>
              </Button>
            </div>
          )}

          {/* Loading Skeletons */}
          {isLoading && (
            <div className="grid grid-cols-1 gap-4">
              {Array.from({ length: 4 }).map((_, i) => (
                <div
                  key={i}
                  className="rounded-xl border border-border bg-card p-4 flex flex-col sm:flex-row gap-4"
                >
                  <Skeleton className="h-44 sm:h-36 sm:w-52 rounded-lg shrink-0" />
                  <div className="flex-1 space-y-2 py-2">
                    <Skeleton className="h-6 w-3/4" />
                    <Skeleton className="h-4 w-1/2" />
                    <Skeleton className="h-4 w-1/4" />
                    <div className="flex gap-2 pt-2">
                      <Skeleton className="h-5 w-16 rounded-full" />
                      <Skeleton className="h-5 w-16 rounded-full" />
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* Empty State */}
          {!isLoading && !isError && gyms.length === 0 && (
            <EmptyState
              icon={MapPin}
              title="Aucune salle ne correspond à vos critères"
              description="Essayez d'élargir votre budget maximal, de réinitialiser la ville ou de décocher certains équipements."
              action={{
                label: "Réinitialiser les filtres",
                onClick: resetFilters,
              }}
            />
          )}

          {/* Content Body: Split List & Map on Desktop, Toggle on Mobile */}
          {!isLoading && !isError && gyms.length > 0 && (
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
              {/* Gyms Cards List */}
              <div
                className={cn(
                  "lg:col-span-7 space-y-4",
                  mobileView === "map" && "hidden lg:block"
                )}
              >
                {gyms.map((gym) => (
                  <div
                    key={gym.id}
                    onMouseEnter={() => setSelectedGymId(gym.id)}
                    onMouseLeave={() => setSelectedGymId(null)}
                  >
                    <GymCard
                      gym={gym}
                      isSelected={selectedGymId === gym.id}
                      onSelect={(g) => setSelectedGymId(g.id)}
                    />
                  </div>
                ))}
              </div>

              {/* Map Panel synced with list */}
              <div
                className={cn(
                  "lg:col-span-5 h-[550px] lg:h-[calc(100vh-14rem)] sticky top-24",
                  mobileView === "list" && "hidden lg:block"
                )}
              >
                <GymsMap
                  gyms={gyms}
                  selectedGymId={selectedGymId}
                  onSelectGym={(g) => setSelectedGymId(g.id)}
                  userLocation={userLocation}
                />
              </div>
            </div>
          )}
        </main>
      </div>

      {/* ========================================================= */}
      {/* 3. MOBILE BOTTOM SHEET FOR FILTERS                        */}
      {/* ========================================================= */}
      {isFilterSheetOpen && (
        <div
          className="fixed inset-0 z-50 flex items-end justify-center bg-black/60 backdrop-blur-sm md:hidden animate-in fade-in"
          role="dialog"
          aria-modal="true"
        >
          <div className="relative w-full max-h-[85vh] overflow-y-auto rounded-t-3xl border-t border-border bg-card p-6 shadow-2xl animate-in slide-in-from-bottom duration-300">
            <div className="flex items-center justify-between pb-4 mb-4 border-b border-border/40">
              <span className="font-bold text-base text-foreground flex items-center gap-2">
                <SlidersHorizontal className="h-4 w-4 text-gym" />
                <span>Filtres de recherche</span>
              </span>
              <button
                type="button"
                onClick={() => setIsFilterSheetOpen(false)}
                className="p-1.5 text-muted-foreground hover:text-foreground rounded-full"
                aria-label="Fermer les filtres"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <GymFiltersPanel
              filters={filters}
              onFilterChange={updateFilters}
              onReset={resetFilters}
              isLocating={isLocating}
              onLocateMe={handleLocateMe}
            />

            <div className="mt-6 pt-4 border-t border-border/40">
              <Button
                variant="gym"
                onClick={() => setIsFilterSheetOpen(false)}
                className="w-full text-sm font-semibold"
                data-testid="gyms-mobile-apply-filters-button"
              >
                Voir les résultats ({gyms.length})
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default function GymsPage() {
  return (
    <div className="container py-6 md:py-10">
      <Suspense
        fallback={
          <div className="space-y-6">
            <Skeleton className="h-14 w-1/3" />
            <div className="grid grid-cols-1 md:grid-cols-12 gap-6">
              <Skeleton className="hidden md:block md:col-span-4 h-96 rounded-2xl" />
              <div className="md:col-span-8 space-y-4">
                <Skeleton className="h-48 w-full rounded-2xl" />
                <Skeleton className="h-48 w-full rounded-2xl" />
              </div>
            </div>
          </div>
        }
      >
        <GymsContent />
      </Suspense>
    </div>
  );
}

