export function SkeletonResults() {
  return (
    <div aria-busy="true" aria-label="Loading locality results" className="space-y-3">
      {[1, 2, 3, 4].map((n) => (
        <div
          key={n}
          className="animate-pulse rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"
        >
          <div className="flex items-start justify-between">
            <div className="space-y-2 w-1/2">
              <div className="h-5 w-3/4 rounded bg-slate-200 dark:bg-slate-800" />
              <div className="h-4 w-1/2 rounded bg-slate-100 dark:bg-slate-800/70" />
            </div>
            <div className="h-12 w-20 rounded-lg bg-slate-200 dark:bg-slate-800" />
          </div>
          <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
            {[1, 2, 3, 4].map((c) => (
              <div
                key={c}
                className="h-14 rounded-lg bg-slate-100 dark:bg-slate-800/60"
              />
            ))}
          </div>
          <div className="mt-3 h-4 w-2/3 rounded bg-slate-100 dark:bg-slate-800/60" />
        </div>
      ))}
    </div>
  );
}
