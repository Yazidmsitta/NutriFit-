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
    default: {
      iconBg: "bg-primary/10 text-primary border-primary/20 shadow-sm",
      borderTop: "from-primary/40 to-transparent",
    },
    gym: {
      iconBg: "bg-blue-500/10 text-blue-600 dark:text-blue-400 border-blue-500/20 shadow-sm",
      borderTop: "from-blue-500/40 to-transparent",
    },
    nutrition: {
      iconBg: "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/20 shadow-sm",
      borderTop: "from-emerald-500/40 to-transparent",
    },
    coach: {
      iconBg: "bg-purple-500/10 text-purple-600 dark:text-purple-400 border-purple-500/20 shadow-sm",
      borderTop: "from-purple-500/40 to-transparent",
    },
  };

  const currentAccent = accentStyles[accent] || accentStyles.default;

  return (
    <Card className={cn("relative overflow-hidden group hover:-translate-y-0.5 transition-all duration-200", className)}>
      {/* Subtle top accent gradient line */}
      <div className={cn("absolute top-0 inset-x-0 h-1 bg-gradient-to-r opacity-70 group-hover:opacity-100 transition-opacity", currentAccent.borderTop)} />

      <CardContent className="p-6">
        <div className="flex items-center justify-between pb-3">
          <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">{title}</p>
          {Icon && (
            <div
              className={cn(
                "flex h-10 w-10 items-center justify-center rounded-xl border transition-transform duration-200 group-hover:scale-105",
                currentAccent.iconBg
              )}
            >
              <Icon className="h-5 w-5" aria-hidden="true" />
            </div>
          )}
        </div>
        
        <div className="flex flex-col gap-1.5">
          <div className="text-2xl sm:text-3xl font-extrabold tracking-tight text-foreground tabular-nums">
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
