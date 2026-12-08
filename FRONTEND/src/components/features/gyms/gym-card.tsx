import * as React from "react";
import Image from "next/image";
import Link from "next/link";
import { MapPin, Dumbbell, ExternalLink } from "lucide-react";
import { Gym } from "@/types";
import { Card, CardContent } from "@/components/ui/card";
import { Rating } from "@/components/ui/rating";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export interface GymCardProps {
  gym: Gym & { openNow?: boolean; distanceKm?: number };
  isSelected?: boolean;
  onSelect?: (gym: Gym) => void;
  className?: string;
}

export function GymCard({ gym, isSelected, onSelect, className }: GymCardProps) {
  return (
    <Card
      data-testid={`gym-card-${gym.id}`}
      onClick={() => onSelect && onSelect(gym)}
      className={cn(
        "group cursor-pointer overflow-hidden border transition-all duration-200 hover:shadow-lg",
        isSelected
          ? "border-gym ring-2 ring-gym/30 shadow-md bg-gym/5 dark:bg-gym/10"
          : "border-border hover:border-gym/50 bg-card",
        className
      )}
    >
      <div className="flex flex-col sm:flex-row">
        {/* Gym Image */}
        <div className="relative h-44 sm:h-auto sm:w-52 shrink-0 overflow-hidden bg-muted">
          <Image
            src={
              gym.imageUrl ||
              "https://images.unsplash.com/photo-1534438327276-14e5300c3a48?q=80&w=600&auto=format&fit=crop"
            }
            alt={gym.name}
            fill
            className="object-cover transition-transform duration-300 group-hover:scale-105"
            sizes="(max-width: 640px) 100vw, 220px"
          />
          {gym.openNow !== undefined && (
            <div className="absolute top-2.5 left-2.5">
              <span
                className={cn(
                  "px-2.5 py-1 rounded-full text-[11px] font-semibold tracking-wide backdrop-blur-md shadow-sm",
                  gym.openNow
                    ? "bg-emerald-600/90 text-white"
                    : "bg-slate-800/80 text-slate-200"
                )}
              >
                {gym.openNow ? "Ouvert" : "Fermé"}
              </span>
            </div>
          )}
          {gym.distanceKm !== undefined && (
            <div className="absolute bottom-2.5 left-2.5">
              <span className="px-2 py-0.5 rounded-md text-[10px] font-bold bg-black/60 text-white backdrop-blur-sm">
                {gym.distanceKm.toFixed(1)} km
              </span>
            </div>
          )}
        </div>

        {/* Gym Details */}
        <CardContent className="flex flex-1 flex-col justify-between p-4 sm:p-5">
          <div className="space-y-2">
            <div className="flex items-start justify-between gap-2">
              <div>
                <h3 className="font-bold text-base sm:text-lg text-foreground group-hover:text-gym transition-colors">
                  {gym.name}
                </h3>
                <div className="flex items-center gap-1.5 text-xs text-muted-foreground mt-0.5">
                  <MapPin className="h-3.5 w-3.5 shrink-0 text-gym" />
                  <span className="truncate">
                    {gym.address}, {gym.city}
                  </span>
                </div>
              </div>

              {/* Price badge */}
              <div className="text-right shrink-0">
                <span className="text-lg font-extrabold text-foreground tabular-nums">
                  {gym.pricingPerMonth}€
                </span>
                <span className="text-[11px] text-muted-foreground block">/mois</span>
              </div>
            </div>

            {/* Rating */}
            <div className="flex items-center gap-2 pt-1">
              <Rating value={gym.rating} showNumber size="sm" />
              <span className="text-xs text-muted-foreground">
                ({gym.reviewCount} avis)
              </span>
            </div>

            {/* Amenities tags */}
            {gym.amenities && gym.amenities.length > 0 && (
              <div className="flex flex-wrap gap-1.5 pt-2">
                {gym.amenities.slice(0, 4).map((amenity, idx) => (
                  <span
                    key={idx}
                    className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] font-medium bg-muted/80 text-muted-foreground"
                  >
                    <Dumbbell className="h-3 w-3 text-gym" />
                    <span>{amenity}</span>
                  </span>
                ))}
                {gym.amenities.length > 4 && (
                  <span className="px-1.5 py-0.5 rounded-md text-[11px] font-medium bg-muted text-muted-foreground">
                    +{gym.amenities.length - 4}
                  </span>
                )}
              </div>
            )}
          </div>

          {/* Action Footer */}
          <div className="flex items-center justify-end gap-2 pt-4 mt-2 border-t border-border/40">
            <Link
              href={`/gyms/${gym.id}`}
              onClick={(e) => e.stopPropagation()}
              className="text-xs font-semibold text-gym hover:underline inline-flex items-center gap-1"
            >
              <span>Voir la fiche</span>
              <ExternalLink className="h-3 w-3" />
            </Link>
          </div>
        </CardContent>
      </div>
    </Card>
  );
}

