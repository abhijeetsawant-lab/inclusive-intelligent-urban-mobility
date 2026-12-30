import React, { useEffect, useRef, useState } from "react";
import { MapPin, Search, Shield, X } from "lucide-react";
import { mobilityApi } from "../services/api";
import type { Stop } from "../types/mobility";

interface StopAutocompleteProps {
  id: string;
  label: string;
  placeholder?: string;
  selectedStop: Stop | null;
  onSelect: (stop: Stop | null) => void;
  fallbackSuggestions?: Stop[];
  disabled?: boolean;
}

export function StopAutocomplete({
  id,
  label,
  placeholder = "Type stop name or BusStopID (e.g., Mill Corner, University Gate)...",
  selectedStop,
  onSelect,
  fallbackSuggestions = [],
  disabled = false,
}: StopAutocompleteProps) {
  const [query, setQuery] = useState(selectedStop?.name ?? "");
  const [open, setOpen] = useState(false);
  const [results, setResults] = useState<Stop[]>(fallbackSuggestions);
  const [loading, setLoading] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setQuery(selectedStop?.name ?? "");
  }, [selectedStop]);

  useEffect(() => {
    const handleOutside = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", handleOutside);
    return () => document.removeEventListener("mousedown", handleOutside);
  }, []);

  useEffect(() => {
    if (!open) return;
    let active = true;
    const timer = window.setTimeout(() => {
      setLoading(true);
      mobilityApi
        .searchStops(query, 15)
        .then((data) => {
          if (active) setResults(data);
        })
        .catch(() => {
          if (active) setResults(fallbackSuggestions);
        })
        .finally(() => {
          if (active) setLoading(false);
        });
    }, 150);

    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [query, open, fallbackSuggestions]);

  return (
    <div ref={containerRef} className="relative">
      <label htmlFor={id} className="block text-sm font-semibold text-navy-900 mb-1.5">
        {label}
      </label>
      <div className="relative">
        <Search
          className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400"
          aria-hidden="true"
        />
        <input
          id={id}
          type="text"
          role="combobox"
          aria-expanded={open}
          aria-autocomplete="list"
          value={query}
          disabled={disabled}
          placeholder={placeholder}
          onFocus={() => setOpen(true)}
          onChange={(e) => {
            setQuery(e.target.value);
            setOpen(true);
            if (selectedStop && e.target.value !== selectedStop.name) {
              onSelect(null);
            }
          }}
          className="w-full rounded-lg border border-slate-300 bg-white pl-9 pr-9 py-2.5 text-sm text-navy-900 min-h-[44px] disabled:bg-slate-100"
        />
        {query && !disabled && (
          <button
            type="button"
            aria-label={`Clear ${label}`}
            onClick={() => {
              setQuery("");
              onSelect(null);
              setOpen(true);
            }}
            className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
          >
            <X className="h-4 w-4" />
          </button>
        )}
      </div>

      {selectedStop && (
        <div className="mt-1 flex flex-wrap items-center gap-2 text-[11px] text-slate-600">
          <span className="font-mono">
            BusStopID #{selectedStop.external_stop_id} • {selectedStop.latitude.toFixed(5)},{" "}
            {selectedStop.longitude.toFixed(5)}
          </span>
          {selectedStop.is_pilot_candidate && (
            <span className="rounded bg-indigo-50 px-1.5 py-0.5 font-semibold text-indigo-800 border border-indigo-200">
              Pilot #{selectedStop.pilot_sequence}
            </span>
          )}
          {selectedStop.matched_shelters && selectedStop.matched_shelters.length > 0 && (
            <span className="rounded bg-emerald-50 px-1.5 py-0.5 font-semibold text-emerald-800 border border-emerald-200">
              Shelter {selectedStop.matched_shelters[0].distance_meters}m
            </span>
          )}
        </div>
      )}

      {open && !disabled && (
        <div className="absolute z-40 mt-1 max-h-64 w-full overflow-y-auto rounded-xl border border-slate-200 bg-white shadow-lg">
          {loading ? (
            <div className="px-4 py-3 text-xs text-slate-500">Searching GIS stops...</div>
          ) : results.length === 0 ? (
            <div className="px-4 py-3 text-xs text-slate-500">
              No matching bus stops found in Chhatrapati Sambhajinagar GIS dataset.
            </div>
          ) : (
            <ul role="listbox" className="divide-y divide-slate-100">
              {results.map((st) => (
                <li key={st.id}>
                  <button
                    type="button"
                    role="option"
                    aria-selected={selectedStop?.id === st.id}
                    onClick={() => {
                      onSelect(st);
                      setQuery(st.name);
                      setOpen(false);
                    }}
                    className="flex w-full items-start justify-between gap-2 px-3.5 py-2.5 text-left hover:bg-teal-50/70 transition-colors"
                  >
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5 text-sm font-semibold text-navy-900 truncate">
                        <MapPin className="h-3.5 w-3.5 text-teal-700 shrink-0" />
                        <span className="truncate">{st.name}</span>
                      </div>
                      <div className="text-[11px] text-slate-500 font-mono">
                        ID {st.external_stop_id} • {st.latitude.toFixed(5)},{" "}
                        {st.longitude.toFixed(5)}
                      </div>
                    </div>
                    <div className="flex flex-col items-end gap-1 shrink-0">
                      {st.is_pilot_candidate && (
                        <span className="rounded bg-indigo-50 px-1.5 py-0.5 text-[10px] font-bold text-indigo-800 border border-indigo-200">
                          Pilot #{st.pilot_sequence}
                        </span>
                      )}
                      {st.matched_shelters && st.matched_shelters.length > 0 && (
                        <span className="inline-flex items-center gap-0.5 rounded bg-emerald-50 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-800 border border-emerald-200">
                          <Shield className="h-2.5 w-2.5" />
                          Shelter
                        </span>
                      )}
                    </div>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
