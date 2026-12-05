"use client";

import React from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import * as z from "zod";
import { MessageSquare, Send } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Rating } from "@/components/ui/rating";
import { GymReview } from "@/types";
import { ProgressBar } from "@/components/ui/progress-bar";

const reviewSchema = z.object({
  rating: z.number().min(1, "Veuillez attribuer une note minimale d'1 étoile").max(5),
  comment: z
    .string()
    .min(5, "Votre commentaire doit comporter au moins 5 caractères")
    .max(500, "Le commentaire ne peut excéder 500 caractères"),
});

type ReviewFormData = z.infer<typeof reviewSchema>;

export interface GymReviewsSectionProps {
  gymId: string;
  reviews: GymReview[];
  averageRating: number;
  totalCount: number;
  onSubmitReview: (data: ReviewFormData) => Promise<void>;
  isLoadingSubmit?: boolean;
}

export function GymReviewsSection({
  gymId,
  reviews,
  averageRating,
  totalCount,
  onSubmitReview,
  isLoadingSubmit,
}: GymReviewsSectionProps) {
  const {
    register,
    handleSubmit,
    setValue,
    watch,
    reset,
    formState: { errors },
  } = useForm<ReviewFormData>({
    resolver: zodResolver(reviewSchema),
    defaultValues: {
      rating: 5,
      comment: "",
    },
  });

  const selectedRating = watch("rating");

  // Calcul de distribution des notes 1 à 5 étoiles
  const distribution = [5, 4, 3, 2, 1].map((star) => {
    const count = reviews.filter((r) => Math.round(r.rating) === star).length;
    const percentage = reviews.length > 0 ? Math.round((count / reviews.length) * 100) : 0;
    return { star, count, percentage };
  });

  const handleFormSubmit = async (data: ReviewFormData) => {
    await onSubmitReview(data);
    reset();
  };

  return (
    <section className="space-y-6">
      <div className="flex items-center gap-2">
        <MessageSquare className="h-5 w-5 text-gym" />
        <h2 className="text-xl font-bold text-foreground">Avis des membres</h2>
      </div>

      {/* Rating Summary & Distribution Grid */}
      <div className="grid grid-cols-1 md:grid-cols-12 gap-6 rounded-2xl border border-border bg-card p-6 shadow-sm">
        {/* Left Score */}
        <div className="md:col-span-4 flex flex-col items-center justify-center text-center border-b md:border-b-0 md:border-r border-border/60 pb-6 md:pb-0 md:pr-6">
          <span className="text-5xl font-black text-foreground tabular-nums">
            {averageRating.toFixed(1)}
          </span>
          <div className="mt-2">
            <Rating value={averageRating} size="lg" />
          </div>
          <span className="text-xs text-muted-foreground mt-1">
            Basé sur {totalCount} avis certifiés
          </span>
        </div>

        {/* Right Distribution Bars */}
        <div className="md:col-span-8 flex flex-col justify-center space-y-2">
          {distribution.map((d) => (
            <div key={d.star} className="flex items-center gap-3 text-xs">
              <span className="w-12 font-semibold text-muted-foreground">{d.star} étoiles</span>
              <div className="flex-1">
                <ProgressBar value={d.percentage} size="sm" variant="gym" showValue={false} />
              </div>
              <span className="w-8 text-right text-muted-foreground tabular-nums">
                {d.percentage}%
              </span>
            </div>
          ))}
        </div>
      </div>

      {/* Review submission Form */}
      <div className="rounded-2xl border border-border/80 bg-card p-6 shadow-sm space-y-4">
        <h3 className="text-sm font-bold text-foreground">Laisser un avis</h3>
        <form onSubmit={handleSubmit(handleFormSubmit)} className="space-y-4">
          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-muted-foreground">Votre note</label>
            <div>
              <Rating
                value={selectedRating}
                readOnly={false}
                size="lg"
                onChange={(v) => setValue("rating", v)}
              />
            </div>
            {errors.rating && (
              <p className="text-xs text-destructive">{errors.rating.message}</p>
            )}
          </div>

          <div className="space-y-1.5">
            <label htmlFor="comment" className="text-xs font-semibold text-muted-foreground">
              Votre commentaire
            </label>
            <textarea
              id="comment"
              rows={3}
              placeholder="Ambiance, propreté des vestiaires, qualité des machines, disponibilité des coachs..."
              className="w-full rounded-xl border border-input bg-background p-3.5 text-sm text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-gym placeholder:text-muted-foreground"
              data-testid="gym-review-comment-textarea"
              {...register("comment")}
            />
            {errors.comment && (
              <p className="text-xs text-destructive">{errors.comment.message}</p>
            )}
          </div>

          <div className="flex justify-end">
            <Button
              type="submit"
              variant="gym"
              isLoading={isLoadingSubmit}
              className="gap-2 text-xs font-bold"
              data-testid="gym-review-submit-button"
            >
              <span>Publier l&apos;avis</span>
              <Send className="h-3.5 w-3.5" />
            </Button>
          </div>
        </form>
      </div>

      {/* Existing Reviews List */}
      <div className="space-y-3">
        {reviews.map((rev) => (
          <div
            key={rev.id}
            className="rounded-2xl border border-border bg-card p-5 space-y-2.5 transition-all hover:border-gym/30"
          >
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="h-9 w-9 rounded-full bg-gym/10 text-gym font-bold flex items-center justify-center text-xs">
                  {rev.userName[0]}
                </div>
                <div>
                  <h4 className="font-bold text-sm text-foreground">{rev.userName}</h4>
                  <p className="text-[11px] text-muted-foreground">{rev.createdAt}</p>
                </div>
              </div>

              <Rating value={rev.rating} size="sm" />
            </div>

            <p className="text-sm text-muted-foreground leading-relaxed pl-12">{rev.comment}</p>
          </div>
        ))}
      </div>
    </section>
  );
}

