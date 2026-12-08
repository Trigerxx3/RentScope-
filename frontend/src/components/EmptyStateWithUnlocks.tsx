"use client";

import { SearchX, Sparkles } from "lucide-react";
import { EmptyStateInfo, UnlockSuggestion } from "@/lib/types";

interface EmptyStateWithUnlocksProps {
  emptyState: EmptyStateInfo | null;
  includeLowConfidence: boolean;
  rawCount: number;
  onEnableLowConfidence: () => void;
  onApplyUnlock: (suggestion: UnlockSuggestion) => void;
}

export function EmptyStateWithUnlocks({
  emptyState,
  includeLowConfidence,
  rawCount,
  onEnableLowConfidence,
  onApplyUnlock,
}: EmptyStateWithUnlocksProps) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-6 text-center shadow-sm dark:border-slate-800 dark:bg-slate-900 sm:p-8">
      <SearchX className="mx-auto h-10 w-10 text-slate-400" />
      <h3 className="mt-3 text-base font-semibold text-slate-900 dark:text-white">
        {emptyState?.message || "No localities match your current filters"}
      </h3>
      <p className="mx-auto mt-1.5 max-w-md text-xs leading-relaxed text-slate-600 dark:text-slate-400">
        {emptyState?.suggestion ||
          "Try widening your budget or commute limit to discover nearby neighborhoods."}
      </p>

      <div className="mt-5 flex flex-wrap justify-center gap-2">
        {emptyState?.unlock_suggestions?.map((sug) => (
          <button
            key={sug.action_key}
            type="button"
            onClick={() => onApplyUnlock(sug)}
            className="inline-flex min-h-[40px] items-center gap-1.5 rounded-lg bg-blue-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-blue-700 transition-colors"
          >
            <Sparkles className="h-3.5 w-3.5" />
            <span>
              {sug.label} → unlocks <strong>{sug.unlocked_count}</strong>{" "}
              {sug.unlocked_count === 1 ? "locality" : "localities"}
            </span>
          </button>
        ))}

        {!includeLowConfidence && rawCount > 0 && (
          <button
            type="button"
            onClick={onEnableLowConfidence}
            className="inline-flex min-h-[40px] items-center rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-600 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
          >
            Show {rawCount} limited-data localities
          </button>
        )}
      </div>
    </div>
  );
}
