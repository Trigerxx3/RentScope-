import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Ranked Bengaluru Neighborhoods",
  description:
    "Filter and rank Bangalore neighborhoods by asking rent per sq ft, commute time, operational Namma Metro distance, and OpenStreetMap amenities.",
};

export default function ResultsLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return children;
}

