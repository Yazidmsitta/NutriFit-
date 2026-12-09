import * as React from "react";
import { cn } from "@/lib/utils";
import { Card, CardContent } from "@/components/ui/card";
import { LucideIcon, ArrowUpRight, ArrowDownRight } from "lucide-react";

export interface StatCardProps {
  title: string;
  value: string | number;
  description?: string;
  icon?: LucideIcon;
  trend?: {
    value: number;
    isPositive?: boolean;
    label?: string;
  };
  accent?: "default" | "gym" | "nutrition" | "coach";
  className?: string;
}

export function StatCard({
  title,
  value,
  description,
  icon: Icon,
  trend,
  accent = "default",
  className,
}: StatCardProps) {
  // Une seule teinte d'icône pour tous les indicateurs : la grille reste calme et lisible.
  const accentStyles = {
    default: { iconBg: "bg-muted text-foreground", borderTop: "" },
    gym: { iconBg: "bg-muted text-foreground", borderTop: "" },
    nutrition: { iconBg: "bg-muted text-foreground", borderTop: "" },
    coach: { iconBg: "bg-muted text-foreground", borderTop: "" },
  };

  const currentAccent = accentStyles[accent] || accentStyles.default;

  return (
    <Card className={cn("relative overflow-hidden", className)}>

      <CardContent className="p-6">
        <div className="flex items-start justify-between gap-3 pb-3">
          <p className="pt-1 text-sm font-medium text-muted-foreground">{title}</p>
          {Icon && (
            <div
              className={cn(
                "flex h-9 w-9 shrink-0 items-center justify-center rounded-xl",
                currentAccent.iconBg
              )}
            >
              <Icon className="h-[18px] w-[18px]" aria-hidden="true" />
            </div>
          )}
        </div>
        
        <div className="flex flex-col gap-1.5">
          <div className="font-display text-3xl sm:text-4xl font-bold tracking-tight text-foreground tabular-nums">
            {value}
          </div>
          
          {(description || trend) && (
            <div className="flex items-center flex-wrap gap-2 text-xs text-muted-foreground pt-0.5">
              {trend && (
                <span
                  className={cn(
                    "inline-flex items-center gap-0.5 px-2 py-0.5 rounded-full font-bold text-[11px]",
                    trend.isPositive
                      ? "bg-lime-400/15 text-lime-700 dark:text-lime-300 border border-lime-500/25"
                      : "bg-rose-500/10 text-rose-600 dark:text-rose-400 border border-rose-500/20"
                  )}
                >
                  {trend.isPositive ? <ArrowUpRight className="h-3 w-3" /> : <ArrowDownRight className="h-3 w-3" />}
                  {trend.value > 0 ? "+" : ""}
                  {trend.value}%
                </span>
              )}
              {trend?.label && <span>{trend.label}</span>}
              {!trend && description && <span className="line-clamp-2">{description}</span>}
            </div>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
