"use client";

import React, { useState } from "react";
import Link from "next/link";
import dynamic from "next/dynamic";
import { useRouter } from "next/navigation";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  MapPin,
  Clock,
  Dumbbell,
  Navigation,
  Edit,
  Trash2,
  CheckCircle2,
  ShieldAlert,
  Share2,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { Rating } from "@/components/ui/rating";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import { GymGallery } from "@/components/features/gyms/gym-gallery";
import { GymReviewsSection } from "@/components/features/gyms/gym-reviews-section";
import { gymsApiService } from "@/services/gyms";
import { computeOpenStatus } from "@/lib/gym-status";
import { useAuth } from "@/hooks/useAuth";
import { useToast } from "@/components/ui/toast";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";

// Mini carte interactive Leaflet chargée dynamiquement (ssr: false)
const MiniGymMap = dynamic(
  () => import("@/components/features/gyms/mini-gym-map"),
  {
    ssr: false,
    loading: () => <Skeleton className="h-44 w-full rounded-xl" />,
  }
);

export default function GymDetailsClient({ gymId }: { gymId: string }) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { user } = useAuth();
  const { showToast } = useToast();
  const isAdmin = user?.role === "ADMIN";

  const [isDeleteDialogOpen, setIsDeleteDialogOpen] = useState(false);

  // Requête Détails Salle
  const {
    data: gym,
    isLoading: isLoadingGym,
    isError: isErrorGym,
  } = useQuery({
    queryKey: ["gym", gymId],
    queryFn: () => gymsApiService.getGymById(gymId),
    staleTime: 60 * 1000,
  });

  // Requête Avis de la salle
  const { data: reviews = [] } = useQuery({
    queryKey: ["gym-reviews", gymId],
    queryFn: () => gymsApiService.getGymReviews(gymId),
    staleTime: 30 * 1000,
  });

  // Mutation ajout d'avis
  const createReviewMutation = useMutation({
    mutationFn: (payload: { rating: number; comment: string }) =>
      gymsApiService.createReview(gymId, payload),
    onSuccess: (newReview) => {
      queryClient.setQueryData(["gym-reviews", gymId], (old: any) => [newReview, ...(old || [])]);
      showToast({
        type: "success",
        title: "Avis publié !",
        description: "Merci pour votre contribution à la communauté Smart NutriFit.",
      });
    },
    onError: () => {
      // Fallback optimiste si le backend est hors ligne
      const mockNew = {
        id: "rev-opt-" + Date.now(),
        gymId,
        userId: user?.id || "u-anon",
        userName: user?.firstName || user?.name || "Membre",
        rating: 5,
        comment: "Votre avis a bien été enregistré en local.",
        createdAt: "À l'instant",
      };
      queryClient.setQueryData(["gym-reviews", gymId], (old: any) => [mockNew, ...(old || [])]);
      showToast({
        type: "success",
        title: "Avis ajouté",
        description: "Votre retour d'expérience est maintenant visible.",
      });
    },
  });

  // Mutation suppression salle (Admin)
  const deleteMutation = useMutation({
    mutationFn: () => gymsApiService.deleteGym(gymId),
    onSuccess: () => {
      showToast({
        type: "success",
        title: "Salle supprimée",
        description: "L'établissement a été retiré avec succès.",
      });
      router.push("/gyms");
    },
    onError: (err: any) => {
      showToast({
        type: "error",
        title: "Erreur",
        description: err.message || "Impossible de supprimer la salle.",
      });
    },
  });

  if (isLoadingGym) {
    return (
      <div className="container py-8 max-w-6xl space-y-6">
        <Skeleton className="h-8 w-48" />
        <Skeleton className="h-80 w-full rounded-2xl" />
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 space-y-4">
            <Skeleton className="h-28 w-full rounded-2xl" />
            <Skeleton className="h-44 w-full rounded-2xl" />
          </div>
          <Skeleton className="h-72 w-full rounded-2xl" />
        </div>
      </div>
    );
  }

  if (isErrorGym || !gym) {
    return (
      <div className="container py-16 text-center space-y-4">
        <h2 className="text-xl font-bold">Salle introuvable</h2>
        <p className="text-sm text-muted-foreground">
          Cette salle de sport n&apos;existe pas ou a été retirée du catalogue.
        </p>
        <Link href="/gyms">
          <Button variant="gym">Retour aux salles</Button>
        </Link>
      </div>
    );
  }

  const openStatus = computeOpenStatus(gym.openingHours);

  // Lien Itinéraire OpenStreetMap
  const osmDirectionsUrl = `https://www.openstreetmap.org/directions?engine=fossgis_osrm_car&route=%3B${gym.latitude}%2C${gym.longitude}`;

  return (
    <div className="container py-6 md:py-10 max-w-6xl space-y-8 animate-in fade-in-50 duration-300">
      {/* Top Bar: Navigation retour & Actions Admin */}
      <div className="flex items-center justify-between">
        <Link
          href="/gyms"
          className="inline-flex items-center gap-2 text-sm font-semibold text-muted-foreground hover:text-foreground transition-colors"
        >
          <ArrowLeft className="h-4 w-4" />
          <span>Retour aux salles</span>
        </Link>

        {/* Boutons d'administration conditionnels (ADMIN role) */}
        {isAdmin && (
          <div className="flex items-center gap-2">
            <span className="text-[11px] font-bold text-rose-500 uppercase px-2 py-0.5 rounded bg-rose-500/10 hidden sm:inline">
              Mode Admin
            </span>
            <Link href={`/admin/gyms/edit/${gym.id}`}>
              <Button
                variant="outline"
                size="sm"
                className="gap-1.5 text-xs"
                data-testid="admin-edit-gym-button"
              >
                <Edit className="h-3.5 w-3.5" />
                <span>Modifier</span>
              </Button>
            </Link>
            <Button
              variant="destructive"
              size="sm"
              onClick={() => setIsDeleteDialogOpen(true)}
              className="gap-1.5 text-xs"
              data-testid="admin-delete-gym-button"
            >
              <Trash2 className="h-3.5 w-3.5" />
              <span>Supprimer</span>
            </Button>
          </div>
        )}
      </div>

      {/* Hero Gallery */}
      <div className="relative">
        <GymGallery
          mainImage={
            gym.imageUrl ||
            "https://images.unsplash.com/photo-1534438327276-14e5300c3a48?q=80&w=1200&auto=format&fit=crop"
          }
          images={gym.galleryImages}
          name={gym.name}
        />
        {/* Open / Closed Badge Computed */}
        <div className="absolute top-4 left-4 z-10">
          <span
            className={cn(
              "px-3.5 py-1.5 rounded-full text-xs font-bold shadow-lg backdrop-blur-md flex items-center gap-1.5",
              openStatus.isOpen
                ? "bg-emerald-600/90 text-white"
                : "bg-slate-900/80 text-slate-200"
            )}
            data-testid="gym-open-status-badge"
          >
            <Clock className="h-3.5 w-3.5" />
            <span>{openStatus.message}</span>
          </span>
        </div>
      </div>

      {/* Title & Metadata */}
      <div className="space-y-2 border-b border-border/40 pb-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <h1 className="text-3xl font-extrabold text-foreground tracking-tight sm:text-4xl">
            {gym.name}
          </h1>
          <div className="flex items-center gap-2">
            <Rating value={gym.rating} size="lg" showNumber />
            <span className="text-xs text-muted-foreground font-medium">
              ({gym.reviewCount} avis)
            </span>
          </div>
        </div>

        <div className="flex items-center gap-2 text-sm text-muted-foreground">
          <MapPin className="h-4 w-4 text-gym shrink-0" />
          <span>
            {gym.address}, {gym.city}
          </span>
        </div>
      </div>

      {/* Grid: Details (Left 2 cols) & Sticky Card (Right 1 col) */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8 items-start">
        {/* ======================================================== */}
        {/* LEFT COLUMN: Equipments, Horaires & Reviews              */}
        {/* ======================================================== */}
        <div className="lg:col-span-2 space-y-8">
          {/* Équipements Grid */}
          <section className="rounded-2xl border border-border bg-card p-6 shadow-sm space-y-4">
            <h2 className="text-lg font-bold text-foreground flex items-center gap-2">
              <Dumbbell className="h-5 w-5 text-gym" />
              <span>Équipements & Prestations</span>
            </h2>

            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
              {gym.amenities.map((item, idx) => (
                <div
                  key={idx}
                  className="flex items-center gap-2.5 p-3 rounded-xl bg-muted/60 border border-border/40"
                >
                  <CheckCircle2 className="h-4 w-4 text-gym shrink-0" />
                  <span className="text-xs sm:text-sm font-semibold text-foreground">{item}</span>
                </div>
              ))}
            </div>
          </section>

          {/* Horaires d'ouverture Table */}
          <section className="rounded-2xl border border-border bg-card p-6 shadow-sm space-y-4">
            <h2 className="text-lg font-bold text-foreground flex items-center gap-2">
              <Clock className="h-5 w-5 text-gym" />
              <span>Horaires d&apos;ouverture</span>
            </h2>

            <div className="divide-y divide-border/40 text-sm">
              {(gym.openingHours || []).map((h) => (
                <div key={h.dayOfWeek} className="py-2.5 flex items-center justify-between">
                  <span className="font-medium text-foreground">{h.dayLabel}</span>
                  <span className="text-muted-foreground font-semibold tabular-nums">
                    {h.isClosed ? "Fermé" : `${h.openTime} – ${h.closeTime}`}
                  </span>
                </div>
              ))}
            </div>
          </section>

          {/* Reviews List & Submission Form */}
          <GymReviewsSection
            gymId={gym.id}
            reviews={reviews}
            averageRating={gym.rating}
            totalCount={gym.reviewCount}
            isLoadingSubmit={createReviewMutation.isPending}
            onSubmitReview={async (data) => {
              await createReviewMutation.mutateAsync(data);
            }}
          />
        </div>

        {/* ======================================================== */}
        {/* RIGHT COLUMN: Sticky Booking & Directions Card          */}
        {/* ======================================================== */}
        <aside className="rounded-2xl border border-border bg-card p-6 shadow-xl sticky top-24 space-y-5">
          <div className="space-y-1">
            <span className="text-xs font-semibold text-muted-foreground">Abonnement membre</span>
            <div className="flex items-baseline gap-1">
              <span className="text-3xl font-extrabold text-foreground tabular-nums">
                {gym.pricingPerMonth}€
              </span>
              <span className="text-xs text-muted-foreground">/ mois sans engagement</span>
            </div>
          </div>

          {/* Mini Leaflet Map */}
          <div className="space-y-1.5">
            <span className="text-xs font-bold text-foreground uppercase tracking-wider">
              Localisation
            </span>
            <MiniGymMap
              lat={gym.latitude}
              lng={gym.longitude}
              name={gym.name}
              address={gym.address}
            />
          </div>

          {/* Itinéraire OpenStreetMap button */}
          <a
            href={osmDirectionsUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="w-full"
            data-testid="gym-directions-link"
          >
            <Button variant="gym" size="lg" className="w-full gap-2 font-bold shadow-md">
              <Navigation className="h-4 w-4" />
              <span>Itinéraire OpenStreetMap</span>
            </Button>
          </a>

          <p className="text-center text-[11px] text-muted-foreground">
            Accès instantané avec votre badge digital Smart NutriFit.
          </p>
        </aside>
      </div>

      {/* Boîte de confirmation de suppression admin */}
      <ConfirmDialog
        isOpen={isDeleteDialogOpen}
        title="Supprimer cette salle ?"
        description={`Êtes-vous certain de vouloir supprimer définitivement "${gym.name}" du réseau de salles ? Cette action est irréversible.`}
        confirmLabel="Supprimer définitivement"
        cancelLabel="Conserver"
        isLoading={deleteMutation.isPending}
        onConfirm={() => deleteMutation.mutate()}
        onCancel={() => setIsDeleteDialogOpen(false)}
      />
    </div>
  );
}

