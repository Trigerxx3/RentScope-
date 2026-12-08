import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Methodology, Sources & Privacy",
  description:
    "Open rental datasets, deterministic Value Score and Amenity Score formulas, confidence thresholds, data limitations, and privacy guarantees.",
};

export default function MethodologyLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return children;
}

