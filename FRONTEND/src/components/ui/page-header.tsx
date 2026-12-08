import * as React from "react";
import { cn } from "@/lib/utils";

export interface PageHeaderProps {
  title: string;
  description?: string;
  badge?: string;
  badgeVariant?: "default" | "gym" | "nutrition" | "coach";
  action?: React.ReactNode;
  className?: string;
}

export function PageHeader({
  title,
  description,
  badge,
  badgeVariant = "default",
  action,
  className,
}: PageHeaderProps) {
  const badgeStyles = {
    default: "bg-muted text-foreground",
    gym: "bg-muted text-foreground",
    nutrition: "bg-lime-400 text-ink-900",
    coach: "bg-ink-900 text-lime-400 dark:bg-lime-400 dark:text-ink-900",
  };

  return (
    <div
      className={cn(
        "flex flex-col gap-4 pb-8 md:flex-row md:items-end md:justify-between",
        className
      )}
    >
      <div className="space-y-1.5">
        <div className="flex items-center gap-3 flex-wrap">
          <h1 className="font-display text-3xl font-bold tracking-tight text-foreground sm:text-4xl">
            {title}
          </h1>
          {badge && (
            <span
              className={cn(
                "inline-flex items-center rounded-full px-3 py-1 text-xs font-semibold",
                badgeStyles[badgeVariant]
              )}
            >
              {badge}
            </span>
          )}
        </div>
        {description && (
          <p className="text-sm text-muted-foreground leading-relaxed max-w-3xl">
            {description}
          </p>
        )}
      </div>

      {action && <div className="flex items-center gap-3 shrink-0">{action}</div>}
    </div>
  );
}
