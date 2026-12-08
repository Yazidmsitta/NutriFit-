import * as React from "react";
import { Star } from "lucide-react";
import { cn } from "@/lib/utils";

export interface RatingProps {
  value: number; // 0 to 5
  max?: number;
  precision?: 0.5 | 1;
  onChange?: (value: number) => void;
  readOnly?: boolean;
  size?: "sm" | "md" | "lg";
  showNumber?: boolean;
  className?: string;
}

export function Rating({
  value,
  max = 5,
  onChange,
  readOnly = true,
  size = "md",
  showNumber = false,
  className,
}: RatingProps) {
  const sizeMap = {
    sm: "h-3.5 w-3.5",
    md: "h-4 w-4",
    lg: "h-6 w-6",
  };

  return (
    <div
      className={cn("inline-flex items-center gap-1", className)}
      role="group"
      aria-label={`Évaluation: ${value} sur ${max} étoiles`}
    >
      <div className="flex items-center gap-0.5">
        {Array.from({ length: max }).map((_, index) => {
          const starValue = index + 1;
          const isFilled = value >= starValue;
          const isHalf = !isFilled && value >= index + 0.5;

          return (
            <button
              key={index}
              type="button"
              disabled={readOnly}
              onClick={() => onChange && onChange(starValue)}
              className={cn(
                "rounded transition-transform focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                !readOnly && "cursor-pointer hover:scale-110",
                readOnly && "cursor-default"
              )}
              aria-label={`${starValue} étoile${starValue > 1 ? "s" : ""}`}
            >
              <Star
                className={cn(
                  sizeMap[size],
                  isFilled
                    ? "fill-amber-400 text-amber-400"
                    : isHalf
                    ? "fill-amber-400/50 text-amber-400"
                    : "fill-muted text-muted-foreground/30"
                )}
              />
            </button>
          );
        })}
      </div>
      {showNumber && (
        <span className="ml-1 text-xs font-semibold text-foreground">
          {value.toFixed(1)}
        </span>
      )}
    </div>
  );
}

