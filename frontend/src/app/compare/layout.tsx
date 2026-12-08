import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Compare Bengaluru Localities",
  description:
    "Compare 2 to 3 Bengaluru neighborhoods side by side across asking rent, rent per sq ft, commute times, metro proximity, and 1 km essentials.",
};

export default function CompareLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return children;
}

