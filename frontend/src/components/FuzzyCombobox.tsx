"use client";

import { useEffect, useId, useMemo, useRef, useState } from "react";
import { Check, ChevronDown, MapPin, Search } from "lucide-react";
import { filterFuzzy } from "@/lib/fuzzy";

export interface ComboboxOption {
  value: string;
  label: string;
  subtitle?: string | null;
  group?: string;
}

interface FuzzyComboboxProps {
  id?: string;
  label: string;
  placeholder?: string;
  options: ComboboxOption[];
  value: string;
  onSelect: (value: string, option?: ComboboxOption) => void;
  allowCustomPinOption?: boolean;
  onSelectCustomPin?: () => void;
}

export function FuzzyCombobox({
  id,
  label,
  placeholder = "Type a workplace or area...",
  options,
  value,
  onSelect,
  allowCustomPinOption = false,
  onSelectCustomPin,
}: FuzzyComboboxProps) {
  const autoId = useId();
  const inputId = id || autoId;
  const listboxId = `${inputId}-listbox`;

  const selectedOption = useMemo(
    () => options.find((o) => o.value === value),
    [options, value]
  );

  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [activeIdx, setActiveIdx] = useState(0);
  const containerRef = useRef<HTMLDivElement | null>(null);

  const filtered = useMemo(() => {
    return filterFuzzy(
      options,
      query,
      (o) => `${o.label} ${o.subtitle ?? ""}`,
      10
    );
  }, [options, query]);

  useEffect(() => {
    const onDocClick = (ev: MouseEvent) => {
      if (
        containerRef.current &&
        !containerRef.current.contains(ev.target as Node)
      ) {
        setOpen(false);
        setQuery("");
      }
    };
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, []);

  const displayText = open
    ? query
    : value === "__custom__"
    ? "Custom office pin on map"
    : selectedOption?.label || "";

  const totalItems = filtered.length + (allowCustomPinOption ? 1 : 0);

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (!open && (e.key === "ArrowDown" || e.key === "Enter")) {
      setOpen(true);
      return;
    }
    if (!open) return;

    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActiveIdx((prev) => (prev + 1) % Math.max(totalItems, 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActiveIdx((prev) =>
        (prev - 1 + Math.max(totalItems, 1)) % Math.max(totalItems, 1)
      );
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (allowCustomPinOption && activeIdx === filtered.length) {
        onSelectCustomPin?.();
        setOpen(false);
        setQuery("");
      } else if (filtered[activeIdx]) {
        onSelect(filtered[activeIdx].value, filtered[activeIdx]);
        setOpen(false);
        setQuery("");
      }
    } else if (e.key === "Escape") {
      setOpen(false);
      setQuery("");
    }
  };

  return (
    <div ref={containerRef} className="relative">
      <label
        htmlFor={inputId}
        className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300"
      >
        {label}
      </label>

      <div className="relative">
        <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
        <input
          id={inputId}
          type="text"
          role="combobox"
          aria-autocomplete="list"
          aria-expanded={open}
          aria-controls={listboxId}
          placeholder={placeholder}
          value={displayText}
          onFocus={() => {
            setOpen(true);
            setQuery("");
            setActiveIdx(0);
          }}
          onChange={(e) => {
            setQuery(e.target.value);
            setOpen(true);
            setActiveIdx(0);
          }}
          onKeyDown={handleKeyDown}
          className="min-h-[44px] w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-9 text-sm font-medium text-slate-900 placeholder:text-slate-400 focus:border-blue-600 focus:outline-none dark:border-slate-600 dark:bg-slate-800 dark:text-slate-100"
        />
        <button
          type="button"
          aria-label={`Toggle ${label} options`}
          onClick={() => setOpen((o) => !o)}
          className="absolute right-1.5 top-1/2 flex h-8 w-8 -translate-y-1/2 items-center justify-center rounded-md text-slate-400 hover:text-slate-700 dark:hover:text-slate-200"
        >
          <ChevronDown className="h-4 w-4" />
        </button>
      </div>

      {open && (
        <ul
          id={listboxId}
          role="listbox"
          className="absolute left-0 right-0 z-50 mt-1.5 max-h-72 overflow-y-auto rounded-xl border border-slate-200 bg-white p-1.5 shadow-xl dark:border-slate-700 dark:bg-slate-900"
        >
          {filtered.length === 0 && !allowCustomPinOption && (
            <li className="px-3 py-2 text-xs text-slate-500">
              No matching locations found.
            </li>
          )}

          {filtered.map((opt, idx) => {
            const isActive = idx === activeIdx;
            const isSelected = opt.value === value;
            return (
              <li
                key={opt.value}
                role="option"
                aria-selected={isSelected}
                onMouseEnter={() => setActiveIdx(idx)}
                onClick={() => {
                  onSelect(opt.value, opt);
                  setOpen(false);
                  setQuery("");
                }}
                className={`flex cursor-pointer items-center justify-between gap-2 rounded-lg px-3 py-2 text-sm transition-colors ${
                  isActive
                    ? "bg-blue-50 text-blue-900 dark:bg-blue-950/60 dark:text-blue-100"
                    : "text-slate-800 hover:bg-slate-50 dark:text-slate-200 dark:hover:bg-slate-800"
                }`}
              >
                <div className="min-w-0">
                  <div className="truncate font-medium">{opt.label}</div>
                  {opt.subtitle && (
                    <div className="truncate text-[11px] text-slate-500 dark:text-slate-400">
                      {opt.subtitle}
                    </div>
                  )}
                </div>
                {isSelected && (
                  <Check className="h-4 w-4 shrink-0 text-blue-600 dark:text-blue-400" />
                )}
              </li>
            );
          })}

          {allowCustomPinOption && (
            <li
              role="option"
              aria-selected={value === "__custom__"}
              onMouseEnter={() => setActiveIdx(filtered.length)}
              onClick={() => {
                onSelectCustomPin?.();
                setOpen(false);
                setQuery("");
              }}
              className={`mt-1 flex cursor-pointer items-center gap-2 rounded-lg border-t border-slate-100 px-3 py-2.5 text-xs font-semibold dark:border-slate-800 ${
                activeIdx === filtered.length
                  ? "bg-blue-50 text-blue-800 dark:bg-blue-950/60 dark:text-blue-200"
                  : "text-blue-700 hover:bg-slate-50 dark:text-blue-400 dark:hover:bg-slate-800"
              }`}
            >
              <MapPin className="h-4 w-4 shrink-0" />
              <span>Pick a custom office location on the map</span>
            </li>
          )}
        </ul>
      )}
    </div>
  );
}
