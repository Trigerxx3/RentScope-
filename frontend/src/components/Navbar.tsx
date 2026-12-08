"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { BookOpen, Compass, Info } from "lucide-react";

export function Navbar() {
  const pathname = usePathname();

  return (
    <header className="sticky top-0 z-40 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3 sm:px-6">
        <div className="flex items-center gap-3">
          <Link href="/" className="flex items-center gap-2.5 group">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-slate-900 text-white font-bold text-sm tracking-tight shadow-sm group-hover:bg-indigo-600 transition-colors">
              BLR
            </div>
            <div>
              <span className="font-semibold text-slate-900 tracking-tight text-base">
                BLR Rent Finder
              </span>
              <span className="hidden sm:inline-block ml-2 rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600">
                Bengaluru Relocation Guide
              </span>
            </div>
          </Link>
        </div>

        <nav className="flex items-center gap-1 sm:gap-2">
          <Link
            href="/"
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition-colors ${
              pathname === "/"
                ? "bg-slate-900 text-white"
                : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
            }`}
          >
            <Compass className="h-4 w-4" />
            <span>Explore</span>
          </Link>
          <Link
            href="/methodology"
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition-colors ${
              pathname === "/methodology"
                ? "bg-slate-900 text-white"
                : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
            }`}
          >
            <BookOpen className="h-4 w-4" />
            <span>Methodology</span>
          </Link>
        </nav>
      </div>

      <div className="border-t border-slate-100 bg-slate-50/90 px-4 py-1.5 text-xs text-slate-600">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2">
          <span className="inline-flex items-center gap-1.5">
            <Info className="h-3.5 w-3.5 text-indigo-600 shrink-0" />
            <span>
              <strong>Data honesty:</strong> Rents shown are{" "}
              <span className="underline decoration-slate-300">listed asking rents</span>{" "}
              (excl. maintenance &amp; deposit), not closed lease contracts. Commutes reflect baseline non-peak road times.
            </span>
          </span>
        </div>
      </div>
    </header>
  );
}
