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
    default: "bg-primary/10 text-primary border-primary/25",
    gym: "bg-blue-500/10 text-blue-600 dark:text-blue-400 border-blue-500/25",
    nutrition:
      "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/25",
    coach:
      "bg-purple-500/10 text-purple-600 dark:text-purple-400 border-purple-500/25",
  };

  return (
    <div
      className={cn(
        "flex flex-col gap-4 pb-6 md:flex-row md:items-center md:justify-between border-b border-border/50",
        className
      )}
    >
      <div className="space-y-1.5">
        <div className="flex items-center gap-3 flex-wrap">
          <h1 className="text-2xl font-extrabold tracking-tight text-foreground sm:text-3xl">
            {title}
          </h1>
          {badge && (
            <span
              className={cn(
                "inline-flex items-center rounded-full border px-3 py-0.5 text-xs font-bold tracking-wide shadow-sm",
                badgeStyles[badgeVariant]
              )}
            >
              {badge}
            </span>
          )}
        </div>
        {description && (
          <p className="text-xs sm:text-sm text-muted-foreground leading-relaxed max-w-3xl">
            {description}
          </p>
        )}
      </div>

      {action && <div className="flex items-center gap-3 shrink-0">{action}</div>}
    </div>
  );
}
