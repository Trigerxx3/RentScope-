"use client";

import Link from "next/link";
import { ArrowRight, GitCompare, X } from "lucide-react";
import { useCompare } from "./CompareContext";

export function CompareTray() {
  const { items, removeItem, clearItems } = useCompare();
  if (items.length === 0) return null;

  const href = `/compare?ids=${items
    .map((it) => encodeURIComponent(it.slug))
    .join(",")}`;

  return (
    <div className="fixed bottom-4 left-1/2 z-40 w-[calc(100%-2rem)] max-w-2xl -translate-x-1/2 rounded-2xl border border-slate-200 bg-white/95 p-3 shadow-2xl backdrop-blur dark:border-slate-700 dark:bg-slate-900/95">
      <div className="flex flex-wrap items-center justify-between gap-2.5">
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="inline-flex items-center gap-1 text-xs font-bold text-slate-800 dark:text-slate-100 mr-1">
            <GitCompare className="h-4 w-4 text-blue-600 dark:text-blue-400" />
            Compare ({items.length}/3):
          </span>
          {items.map((it) => (
            <span
              key={it.slug}
              className="inline-flex items-center gap-1 rounded-full bg-blue-50 px-2.5 py-1 text-xs font-medium text-blue-900 dark:bg-blue-950/70 dark:text-blue-200"
            >
              <span>{it.name}</span>
              <button
                type="button"
                aria-label={`Remove ${it.name} from comparison`}
                onClick={() => removeItem(it.slug)}
                className="rounded-full p-0.5 hover:bg-blue-200/60 dark:hover:bg-blue-900"
              >
                <X className="h-3 w-3" />
              </button>
            </span>
          ))}
        </div>

        <div className="flex items-center gap-2 ml-auto">
          <button
            type="button"
            onClick={clearItems}
            className="text-xs font-medium text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200"
          >
            Clear
          </button>
          <Link
            href={href}
            className="inline-flex min-h-[36px] items-center gap-1 rounded-lg bg-blue-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-blue-700 transition-colors"
          >
            <span>Compare Now</span>
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      </div>
    </div>
  );
}
