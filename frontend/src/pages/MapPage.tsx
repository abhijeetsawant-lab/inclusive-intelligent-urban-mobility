import React, { useEffect, useState } from "react";
import { Bus, Layers, MapPin, Shield } from "lucide-react";
import { CorridorMap } from "../components/CorridorMap";
import { StatusBadge } from "../components/StatusBadge";
import { StopAutocomplete } from "../components/StopAutocomplete";
import { useLanguage } from "../hooks/useLanguage";
import { mobilityApi } from "../services/api";
import type { BusShelter, DemoNetworkSummary, DemoRouteSummary, Stop } from "../types/mobility";
import { formatRouteShort } from "../utils/formatters";

type StopLayerMode = "network" | "extended";

export function MapPage() {
  const { t } = useLanguage();
  const [networkStops, setNetworkStops] = useState<Stop[]>([]);
  const [allSampleStops, setAllSampleStops] = useState<Stop[]>([]);
  const [networkSummary, setNetworkSummary] = useState<DemoNetworkSummary | null>(null);
  const [selectedRoute, setSelectedRoute] = useState<DemoRouteSummary | null>(null);
  const [shelters, setShelters] = useState<BusShelter[]>([]);
  const [showShelters, setShowShelters] = useState(true);
  const [layerMode, setLayerMode] = useState<StopLayerMode>("network");
  const [selectedStop, setSelectedStop] = useState<Stop | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      mobilityApi.getStops({ demoOnly: true, limit: 40 }).catch(() => [] as Stop[]),
      mobilityApi.getStops({ limit: 150 }),
      mobilityApi.getShelters(),
      mobilityApi.getDemoNetwork().catch(() => null),
    ])
      .then(([connected, sample, sh, net]) => {
        setNetworkStops(connected);
        setAllSampleStops(sample);
        setShelters(sh);
        setNetworkSummary(net);
        if (connected.length > 0) {
          setSelectedStop(connected[0]);
        } else if (sample.length > 0) {
          setSelectedStop(sample[0]);
        }
      })
      .catch(() => setError("Failed to load GIS map layers from the transit service."));
  }, []);

  const displayedStops = selectedRoute
    ? selectedRoute.stops
    : layerMode === "extended"
    ? allSampleStops
    : networkStops.length > 0
    ? networkStops
    : allSampleStops;

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <h1 className="text-2xl font-bold text-navy-900">{t("mapTitle")}</h1>
            <p className="mt-1 text-sm text-slate-600">{t("mapSubtitle")}</p>
          </div>
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="inline-flex items-center gap-1 font-semibold text-slate-500">
              <Layers className="h-4 w-4 text-teal-700" /> Layers:
            </span>
            <button
              type="button"
              onClick={() => setShowShelters((v) => !v)}
              aria-pressed={showShelters}
              className={`rounded-lg border px-3 py-1.5 font-semibold transition-colors ${
                showShelters
                  ? "border-amber-400 bg-amber-50 text-amber-900"
                  : "border-slate-300 bg-white text-slate-600"
              }`}
            >
              Shelters ({shelters.length})
            </button>
            <button
              type="button"
              onClick={() => {
                setSelectedRoute(null);
                setLayerMode("network");
              }}
              aria-pressed={!selectedRoute && layerMode === "network"}
              className={`rounded-lg border px-3 py-1.5 font-semibold transition-colors ${
                !selectedRoute && layerMode === "network"
                  ? "border-teal-700 bg-teal-50 text-teal-900"
                  : "border-slate-300 bg-white text-slate-600"
              }`}
            >
              Connected Stops ({networkStops.length})
            </button>
            <button
              type="button"
              onClick={() => {
                setSelectedRoute(null);
                setLayerMode("extended");
              }}
              aria-pressed={!selectedRoute && layerMode === "extended"}
              className={`rounded-lg border px-3 py-1.5 font-semibold transition-colors ${
                !selectedRoute && layerMode === "extended"
                  ? "border-navy-900 bg-slate-100 text-navy-900"
                  : "border-slate-300 bg-white text-slate-600"
              }`}
            >
              Citywide GIS Stops ({allSampleStops.length})
            </button>
          </div>
        </div>
      </section>

      {error && (
        <div
          role="alert"
          className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900"
        >
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="lg:col-span-8">
          <CorridorMap
            stops={displayedStops}
            shelters={shelters}
            showShelters={showShelters}
            originStop={selectedRoute ? selectedRoute.stops[0] : selectedStop}
            destinationStop={
              selectedRoute ? selectedRoute.stops[selectedRoute.stops.length - 1] : null
            }
            heightClass="h-[580px]"
          />
        </div>

        <aside className="lg:col-span-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4 max-h-[580px] overflow-y-auto">
          <StopAutocomplete
            id="map-stop-search"
            label="Locate Any Bus Stop (993 GIS Stops)"
            selectedStop={selectedStop}
            onSelect={(st) => {
              setSelectedRoute(null);
              setSelectedStop(st);
            }}
            fallbackSuggestions={networkStops}
          />

          {networkSummary && networkSummary.routes.length > 0 && (
            <div className="border-t border-slate-100 pt-3 space-y-2">
              <div className="flex items-center justify-between">
                <h2 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                  Bus Routes ({networkSummary.route_count})
                </h2>
                {selectedRoute && (
                  <button
                    type="button"
                    onClick={() => setSelectedRoute(null)}
                    className="text-[11px] font-semibold text-teal-700 underline"
                  >
                    Show all stops
                  </button>
                )}
              </div>
              <ul className="space-y-2">
                {networkSummary.routes.map((rt) => {
                  const isActive = selectedRoute?.route_id === rt.route_id;
                  return (
                    <li key={rt.route_id}>
                      <button
                        type="button"
                        onClick={() => setSelectedRoute(isActive ? null : rt)}
                        className={`w-full rounded-xl border p-3 text-left transition-colors text-xs ${
                          isActive
                            ? "border-teal-600 bg-teal-50"
                            : "border-slate-200 hover:bg-slate-50"
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-bold text-navy-900 flex items-center gap-1.5">
                            <Bus className="h-3.5 w-3.5 text-teal-700 shrink-0" />
                            {formatRouteShort(rt.route_id)} ({rt.stop_count} stops)
                          </span>
                          <span className="text-[11px] font-medium text-slate-500">
                            {rt.total_distance_km} km
                          </span>
                        </div>
                        <div className="mt-1 text-slate-700 font-medium">{rt.route_name}</div>
                        <div className="mt-1 text-[11px] text-teal-800">
                          Next bus: {rt.next_bus_display} • Every {rt.frequency_minutes} min
                        </div>
                      </button>
                    </li>
                  );
                })}
              </ul>
            </div>
          )}

          <div className="border-t border-slate-100 pt-3 space-y-2">
            <h2 className="text-xs font-bold uppercase tracking-wider text-slate-500">
              {selectedRoute
                ? `${formatRouteShort(selectedRoute.route_id)} Stops (${selectedRoute.stops.length})`
                : `Connected Stops (${networkStops.length})`}
            </h2>
            <ul className="space-y-2">
              {(selectedRoute ? selectedRoute.stops : networkStops).map((s) => (
                <li key={s.id}>
                  <button
                    type="button"
                    onClick={() => setSelectedStop(s)}
                    className={`w-full rounded-xl border p-3 text-left transition-colors ${
                      selectedStop?.id === s.id
                        ? "border-teal-600 bg-teal-50"
                        : "border-slate-200 hover:bg-slate-50"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-sm text-navy-900 flex items-center gap-1.5">
                        <MapPin className="h-4 w-4 text-teal-700 shrink-0" />
                        {s.name}
                      </span>
                      <StatusBadge status={s.verification_status} label="GIS" />
                    </div>
                    <div className="mt-1 flex items-center justify-between text-[11px] text-slate-500">
                      <span className="font-mono">Stop #{s.external_stop_id}</span>
                      {s.matched_shelters && s.matched_shelters.length > 0 && (
                        <span className="inline-flex items-center gap-1 text-emerald-700 font-semibold">
                          <Shield className="h-3 w-3" /> {s.matched_shelters[0].distance_meters} m
                        </span>
                      )}
                    </div>
                  </button>
                </li>
              ))}
            </ul>
          </div>
        </aside>
      </div>
    </div>
  );
}
