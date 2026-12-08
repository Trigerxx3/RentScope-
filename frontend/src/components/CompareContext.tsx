"use client";

import { createContext, useContext, useEffect, useState } from "react";

export interface CompareItem {
  slug: string;
  name: string;
}

interface CompareContextValue {
  items: CompareItem[];
  isSelected: (slug: string) => boolean;
  toggleItem: (item: CompareItem) => void;
  removeItem: (slug: string) => void;
  clearItems: () => void;
}

const CompareContext = createContext<CompareContextValue>({
  items: [],
  isSelected: () => false,
  toggleItem: () => {},
  removeItem: () => {},
  clearItems: () => {},
});

const STORAGE_KEY = "blr_compare_shortlist_v1";

export function CompareProvider({ children }: { children: React.ReactNode }) {
  const [items, setItems] = useState<CompareItem[]>([]);

  useEffect(() => {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (Array.isArray(parsed)) {
          setItems(parsed.slice(0, 3));
        }
      }
    } catch {
      // Ignore invalid storage
    }
  }, []);

  const persist = (next: CompareItem[]) => {
    setItems(next);
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    } catch {
      // Ignore storage quota issues
    }
  };

  const isSelected = (slug: string) => items.some((it) => it.slug === slug);

  const toggleItem = (item: CompareItem) => {
    if (isSelected(item.slug)) {
      persist(items.filter((it) => it.slug !== item.slug));
    } else if (items.length < 3) {
      persist([...items, item]);
    } else {
      // Replace oldest selection if user selects a 4th item
      persist([...items.slice(1), item]);
    }
  };

  const removeItem = (slug: string) => {
    persist(items.filter((it) => it.slug !== slug));
  };

  const clearItems = () => persist([]);

  return (
    <CompareContext.Provider
      value={{ items, isSelected, toggleItem, removeItem, clearItems }}
    >
      {children}
    </CompareContext.Provider>
  );
}

export function useCompare() {
  return useContext(CompareContext);
}
