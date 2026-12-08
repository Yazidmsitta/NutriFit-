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
  const accentStyles = {
    default: { iconBg: "bg-muted text-foreground", borderTop: "" },
    gym: { iconBg: "bg-muted text-foreground", borderTop: "" },
    nutrition: { iconBg: "bg-lime-400 text-ink-900", borderTop: "" },
    coach: { iconBg: "bg-ink-900 text-lime-400 dark:bg-lime-400 dark:text-ink-900", borderTop: "" },
  };

  const currentAccent = accentStyles[accent] || accentStyles.default;

  return (
    <Card className={cn("relative overflow-hidden", className)}>

      <CardContent className="p-6">
        <div className="flex items-center justify-between pb-3">
          <p className="text-sm font-medium text-muted-foreground">{title}</p>
          {Icon && (
            <div
              className={cn(
                "flex h-10 w-10 items-center justify-center rounded-xl",
                currentAccent.iconBg
              )}
            >
              <Icon className="h-5 w-5" aria-hidden="true" />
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
                      ? "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20"
                      : "bg-rose-500/10 text-rose-600 dark:text-rose-400 border border-rose-500/20"
                  )}
                >
                  {trend.isPositive ? <ArrowUpRight className="h-3 w-3" /> : <ArrowDownRight className="h-3 w-3" />}
                  {trend.isPositive ? "+" : ""}
                  {trend.value}%
                </span>
              )}
              {trend?.label && <span>{trend.label}</span>}
              {!trend && description && <span className="line-clamp-1">{description}</span>}
            </div>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
