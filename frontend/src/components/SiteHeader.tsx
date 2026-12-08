"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BookOpen,
  Compass,
  GitCompare,
  Info,
  Map as MapIcon,
  Moon,
  Sun,
} from "lucide-react";
import { useCompare } from "./CompareContext";
import { ReportIssueModal } from "./ReportIssueModal";
import { useTheme } from "./ThemeProvider";

export function SiteHeader() {
  const pathname = usePathname();
  const { theme, toggleTheme } = useTheme();
  const { items: compareItems } = useCompare();

  const compareHref =
    compareItems.length > 0
      ? `/compare?ids=${compareItems.map((i) => encodeURIComponent(i.slug)).join(",")}`
      : "/compare";

  const navLinks = [
    { href: "/", label: "Home", icon: Compass, match: (p: string) => p === "/" },
    {
      href: "/results",
      label: "Results",
      icon: Compass,
      match: (p: string) => p.startsWith("/results"),
      hideIcon: false,
    },
    {
      href: "/map",
      label: "Explore Map",
      icon: MapIcon,
      match: (p: string) => p.startsWith("/map"),
    },
    {
      href: compareHref,
      label: compareItems.length > 0 ? `Compare (${compareItems.length})` : "Compare",
      icon: GitCompare,
      match: (p: string) => p.startsWith("/compare"),
    },
    {
      href: "/methodology",
      label: "Methodology",
      icon: BookOpen,
      match: (p: string) => p.startsWith("/methodology"),
    },
  ];

  return (
    <header className="sticky top-0 z-40 border-b border-slate-200 bg-white/95 backdrop-blur dark:border-slate-800 dark:bg-slate-900/95">
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-2 px-4 py-2.5 sm:px-6">
        <Link href="/" className="flex items-center gap-2.5 group shrink-0">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-blue-600 text-white font-bold text-sm tracking-tight shadow-sm group-hover:bg-blue-700 transition-colors">
            BLR
          </div>
          <div className="hidden xs:block sm:block">
            <span className="font-bold text-slate-900 tracking-tight text-base dark:text-white">
              BLR Rent Finder
            </span>
          </div>
        </Link>

        <nav
          aria-label="Primary navigation"
          className="flex items-center gap-1 overflow-x-auto py-0.5"
        >
          {navLinks.map((item) => {
            const Icon = item.icon;
            const active = item.match(pathname);
            return (
              <Link
                key={item.label}
                href={item.href}
                className={`inline-flex min-h-[42px] shrink-0 items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-semibold transition-colors sm:px-3 sm:text-sm ${
                  active
                    ? "bg-blue-600 text-white"
                    : "text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-white"
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </Link>
            );
          })}

          <button
            type="button"
            onClick={toggleTheme}
            aria-label={
              theme === "dark" ? "Switch to light mode" : "Switch to dark mode"
            }
            title={
              theme === "dark" ? "Switch to light mode" : "Switch to dark mode"
            }
            className="ml-1 inline-flex h-[42px] w-[42px] shrink-0 items-center justify-center rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
          >
            {theme === "dark" ? (
              <Sun className="h-4 w-4 text-amber-400" />
            ) : (
              <Moon className="h-4 w-4" />
            )}
          </button>
        </nav>
      </div>

      <div className="border-t border-slate-100 bg-slate-50/90 px-4 py-1.5 text-[11px] text-slate-600 dark:border-slate-800 dark:bg-slate-950/70 dark:text-slate-400">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2">
          <span className="inline-flex items-center gap-1.5">
            <Info className="h-3.5 w-3.5 shrink-0 text-blue-600 dark:text-blue-400" />
            <span>
              Figures are <strong>asking rents from public listings</strong> (excl. deposit &amp; maintenance), not closed leases. Commutes reflect non-peak road times.
            </span>
          </span>
          <ReportIssueModal />
        </div>
      </div>
    </header>
  );
}
