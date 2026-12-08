import { AlertTriangle, CheckCircle2, ShieldCheck } from "lucide-react";

interface ConfidenceBadgeProps {
  confidence: string;
  listingCount: number;
  compact?: boolean;
}

/**
 * Colorblind-safe confidence badge:
 * Uses distinct icons + labels + blue/teal/amber hues (never red vs. green alone).
 */
export function ConfidenceBadge({
  confidence,
  listingCount,
  compact = false,
}: ConfidenceBadgeProps) {
  if (confidence === "high") {
    return (
      <span
        title={`Strong sample: based on ${listingCount} asking listings (30+ listings)`}
        className="inline-flex items-center gap-1 rounded-full bg-sky-50 px-2.5 py-0.5 text-xs font-medium text-sky-900 ring-1 ring-inset ring-sky-600/25 dark:bg-sky-950/60 dark:text-sky-200 dark:ring-sky-400/30"
      >
        <ShieldCheck className="h-3.5 w-3.5 text-sky-600 dark:text-sky-400" />
        {compact
          ? `Strong (${listingCount})`
          : `Strong sample · ${listingCount} listings`}
      </span>
    );
  }

  if (confidence === "medium") {
    return (
      <span
        title={`Reliable sample: based on ${listingCount} asking listings (15–29 listings)`}
        className="inline-flex items-center gap-1 rounded-full bg-teal-50 px-2.5 py-0.5 text-xs font-medium text-teal-900 ring-1 ring-inset ring-teal-600/25 dark:bg-teal-950/60 dark:text-teal-200 dark:ring-teal-400/30"
      >
        <CheckCircle2 className="h-3.5 w-3.5 text-teal-600 dark:text-teal-400" />
        {compact
          ? `Reliable (${listingCount})`
          : `Reliable · ${listingCount} listings`}
      </span>
    );
  }

  return (
    <span
      title={`Limited data: based on only ${listingCount} asking listings (< 15 threshold). Shown below reliable areas.`}
      className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-900 ring-1 ring-inset ring-amber-600/35 dark:bg-amber-950/60 dark:text-amber-200 dark:ring-amber-400/35"
    >
      <AlertTriangle className="h-3.5 w-3.5 text-amber-600 dark:text-amber-400" />
      {compact
        ? `Limited (${listingCount})`
        : `Limited data · ${listingCount} listings`}
    </span>
  );
}
