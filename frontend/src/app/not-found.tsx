import Link from "next/link";
import { Compass, GitCompare, Home, Map as MapIcon } from "lucide-react";

export default function NotFound() {
  return (
    <div className="mx-auto max-w-xl px-4 py-16 text-center sm:px-6">
      <div className="rounded-2xl border border-slate-200 bg-white p-8 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <p className="text-xs font-bold uppercase tracking-widest text-blue-600 dark:text-blue-400">
          404 · Page Not Found
        </p>
        <h1 className="mt-2 text-2xl font-bold text-slate-900 dark:text-white">
          We could not find that neighborhood or page
        </h1>
        <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">
          Check the URL spelling or jump straight into search, the interactive map, or side-by-side comparison.
        </p>

        <div className="mt-6 flex flex-wrap justify-center gap-2.5">
          <Link
            href="/"
            className="inline-flex min-h-[44px] items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700"
          >
            <Home className="h-4 w-4" />
            Home Search
          </Link>
          <Link
            href="/results"
            className="inline-flex min-h-[44px] items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
          >
            <Compass className="h-4 w-4" />
            Browse Results
          </Link>
          <Link
            href="/map"
            className="inline-flex min-h-[44px] items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
          >
            <MapIcon className="h-4 w-4" />
            Explore Map
          </Link>
          <Link
            href="/compare"
            className="inline-flex min-h-[44px] items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
          >
            <GitCompare className="h-4 w-4" />
            Compare
          </Link>
        </div>
      </div>
    </div>
  );
}

