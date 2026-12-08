import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Explore Amenities Map",
  description:
    "Interactive Bengaluru neighborhood map with clustered hospitals, supermarkets, parks, gyms, restaurants, schools, and operational Metro stations within 1 km and 2 km.",
};

export default function MapLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return children;
}

