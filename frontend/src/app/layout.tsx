import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import { CompareProvider } from "@/components/CompareContext";
import { CompareTray } from "@/components/CompareTray";
import { ReportIssueModal } from "@/components/ReportIssueModal";
import { SiteHeader } from "@/components/SiteHeader";
import { ThemeProvider } from "@/components/ThemeProvider";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
  display: "swap",
});

export const metadata: Metadata = {
  title: {
    default: "BLR Rent Finder — Honest Bangalore Rent & Locality Guide",
    template: "%s | BLR Rent Finder",
  },
  description:
    "Find where to rent in Bengaluru based on asking rent per sq ft, commute time to your workplace, OpenStreetMap amenities, and operational Namma Metro access.",
};

const THEME_INIT_SCRIPT = `
(function(){
  try {
    var saved = localStorage.getItem('blr_theme');
    var prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
    if (saved === 'dark' || (!saved && prefersDark)) {
      document.documentElement.classList.add('dark');
    }
  } catch (e) {}
})();
`;

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning className={inter.variable}>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_INIT_SCRIPT }} />
      </head>
      <body className="min-h-screen flex flex-col font-sans">
        <a
          href="#main-content"
          className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-blue-600 focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-white focus:shadow-lg"
        >
          Skip to main content
        </a>
        <ThemeProvider>
          <CompareProvider>
            <SiteHeader />
            <main id="main-content" tabIndex={-1} className="flex-1 pb-20 outline-none">
              {children}
            </main>
            <CompareTray />
            <footer className="mt-12 border-t border-slate-200 bg-white py-6 text-xs text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300">
              <div className="mx-auto flex max-w-7xl flex-col justify-between gap-3 px-4 sm:flex-row sm:items-center sm:px-6">
                <div className="space-y-1">
                  <p>
                    <strong>BLR Rent Finder</strong> — Open datasets (MagicBricks Apache 2.0 &amp; Makaan CC0), OpenStreetMap (ODbL), and OSRM/OpenRouteService.
                  </p>
                  <p className="text-xs text-slate-600 dark:text-slate-300">
                    Privacy: No accounts required, zero personal data collected, no third-party ad trackers.
                  </p>
                </div>
                <div className="flex items-center gap-4">
                  <ReportIssueModal />
                </div>
              </div>
            </footer>
          </CompareProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
