import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  Accessibility,
  ArrowRight,
  Bus,
  Clock,
  Database,
  MessageSquareText,
  Navigation,
  Sparkles,
} from "lucide-react";
import { CorridorMap } from "../components/CorridorMap";
import { StopAutocomplete } from "../components/StopAutocomplete";
import { mobilityApi } from "../services/api";
import type {
  BusShelter,
  DataStatus,
  DemoNetworkSummary,
  DemoNextBus,
  Stop,
} from "../types/mobility";
import { formatRouteShort } from "../utils/formatters";

export function HomeDashboardPage() {
  const navigate = useNavigate();
  const [dataStatus, setDataStatus] = useState<DataStatus | null>(null);
  const [demoNetwork, setDemoNetwork] = useState<DemoNetworkSummary | null>(null);
  const [networkStops, setNetworkStops] = useState<Stop[]>([]);
  const [shelters, setShelters] = useState<BusShelter[]>([]);
  const [nextBus, setNextBus] = useState<DemoNextBus | null>(null);
  const [originStop, setOriginStop] = useState<Stop | null>(null);
  const [destStop, setDestStop] = useState<Stop | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    Promise.all([
      mobilityApi.getDataStatus(),
      mobilityApi.getPilotCorridors(),
      mobilityApi.getShelters(),
      mobilityApi.getDemoNextBus().catch(() => null),
      mobilityApi.getDemoNetwork().catch(() => null),
      mobilityApi.getStops({ demoOnly: true, limit: 40 }).catch(() => [] as Stop[]),
    ])
      .then(([status, pilots, sh, nextB, netSummary, demoStops]) => {
        if (!active) return;
        setDataStatus(status);
        setShelters(sh);
        setNextBus(nextB);
        setDemoNetwork(netSummary);

        const primaryStops =
          demoStops.length > 0
            ? demoStops
            : pilots.length > 0
            ? pilots[0].stops.map((ps) => ps.stop)
            : [];
        setNetworkStops(primaryStops);

        const mc = primaryStops.find((s) => s.external_stop_id === "3624");
        const ug = primaryStops.find((s) => s.external_stop_id === "2991");
        if (mc && ug) {
          setOriginStop(mc);
          setDestStop(ug);
        } else if (primaryStops.length >= 2) {
          setOriginStop(primaryStops[0]);
          setDestStop(primaryStops[primaryStops.length - 1]);
        }
      })
      .catch(() => {
        if (active) {
          setError(
            "Could not reach the transit service right now. Please check that the server is running."
          );
        }
      });
    return () => {
      active = false;
    };
  }, []);

  const handleQuickSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const params = new URLSearchParams();
    if (originStop) params.set("origin", String(originStop.id));
    if (destStop) params.set("destination", String(destStop.id));
    navigate(`/planner${params.toString() ? `?${params.toString()}` : ""}`);
  };

  return (
    <div className="space-y-6">
      {/* Clean Hero Section */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <div className="flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between">
          <div className="max-w-2xl space-y-3">
            <div className="inline-flex items-center gap-2 rounded-full border border-teal-200 bg-teal-50 px-3 py-1 text-xs font-semibold text-teal-800">
              <span className="h-2 w-2 rounded-full bg-teal-600" />
              Chhatrapati Sambhajinagar • Mobility Network
            </div>
            <h1 className="text-2xl font-bold tracking-tight text-navy-900 sm:text-3xl">
              Inclusive &amp; Intelligent Urban Mobility
            </h1>
            <p className="text-sm leading-relaxed text-slate-600 sm:text-base">
              Plan everyday bus journeys across Chhatrapati Sambhajinagar with multi-route
              connections, bus timings, estimated fares, accessibility guidance, and multilingual AI
              voice assistance.
            </p>

            {nextBus && (
              <div className="inline-flex flex-wrap items-center gap-x-4 gap-y-1 rounded-xl border border-slate-200 bg-slate-50 px-4 py-2.5 text-xs text-slate-700">
                <span className="inline-flex items-center gap-1.5 font-semibold text-navy-900">
                  <Clock className="h-3.5 w-3.5 text-teal-700" />
                  {formatRouteShort(nextBus.route_id)} ({nextBus.route_name})
                </span>
                <span>
                  Next bus: <strong className="text-teal-800">{nextBus.next_departure_display}</strong>
                </span>
                {nextBus.following_departure_12h && (
                  <span>
                    Following: <strong>{nextBus.following_departure_12h}</strong>
                  </span>
                )}
              </div>
            )}

            <div className="flex flex-wrap gap-3 pt-1">
              <Link
                to="/planner"
                className="inline-flex items-center gap-2 rounded-xl bg-teal-700 px-5 py-2.5 text-sm font-bold text-white shadow-sm hover:bg-teal-800 transition-colors min-h-[44px]"
              >
                <Navigation className="h-4 w-4" />
                Plan a Journey
              </Link>
              <Link
                to="/assistant"
                className="inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-5 py-2.5 text-sm font-bold text-navy-900 hover:bg-slate-50 transition-colors min-h-[44px]"
              >
                <Sparkles className="h-4 w-4 text-teal-700" />
                Ask AI Assistant
              </Link>
            </div>
          </div>

          {/* Clean Mobility Network Metrics */}
          <div className="grid grid-cols-2 gap-3 sm:w-full lg:w-[360px] shrink-0">
            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
              <div className="text-xs font-medium text-slate-500">Bus Stops</div>
              <div className="mt-1 text-2xl font-bold text-navy-900">
                {dataStatus ? dataStatus.total_stops_count : "—"}
              </div>
              <div className="mt-0.5 text-[11px] text-emerald-700 font-medium">
                GIS Coordinates Verified
              </div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
              <div className="text-xs font-medium text-slate-500">Bus Shelters</div>
              <div className="mt-1 text-2xl font-bold text-navy-900">
                {dataStatus ? dataStatus.total_shelters_count ?? 0 : "—"}
              </div>
              <div className="mt-0.5 text-[11px] text-slate-600">
                {dataStatus?.matched_shelters_count ?? 0} Matched to Stops
              </div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
              <div className="text-xs font-medium text-slate-500">Connected Routes</div>
              <div className="mt-1 text-2xl font-bold text-teal-800">
                {demoNetwork ? `${demoNetwork.route_count} Routes` : "—"}
              </div>
              <div className="mt-0.5 text-[11px] text-slate-600">
                {demoNetwork ? `${demoNetwork.connected_stops_count} Connected Stops` : "Mobility Network"}
              </div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
              <div className="text-xs font-medium text-slate-500">Journey Coverage</div>
              <div className="mt-1 text-2xl font-bold text-navy-900">
                {demoNetwork ? demoNetwork.supported_od_combinations : "—"}
              </div>
              <div className="mt-0.5 text-[11px] text-slate-600">Direct &amp; Transfer Pairs</div>
            </div>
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

      {/* Quick Journey Search + Live Map Preview */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="lg:col-span-5 space-y-5">
          <form
            onSubmit={handleQuickSearch}
            className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4"
          >
            <div className="flex items-center justify-between">
              <h2 className="text-base font-bold text-navy-900">Quick Journey Search</h2>
              <span className="text-xs text-slate-500">
                {dataStatus?.total_stops_count ?? 0} stops indexed
              </span>
            </div>

            <StopAutocomplete
              id="home-origin"
              label="From"
              selectedStop={originStop}
              onSelect={setOriginStop}
              fallbackSuggestions={networkStops}
            />
            <StopAutocomplete
              id="home-destination"
              label="To"
              selectedStop={destStop}
              onSelect={setDestStop}
              fallbackSuggestions={networkStops}
            />

            <button
              type="submit"
              disabled={!originStop || !destStop}
              className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-teal-700 px-4 py-3 text-sm font-bold text-white hover:bg-teal-800 disabled:opacity-50 min-h-[46px]"
            >
              Find Suggested Journeys
              <ArrowRight className="h-4 w-4" />
            </button>
          </form>

          {/* AI Assistant Shortcut */}
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-2.5">
            <div className="flex items-center gap-2 text-sm font-bold text-navy-900">
              <MessageSquareText className="h-5 w-5 text-teal-700" />
              Multilingual AI &amp; Voice Assistant
            </div>
            <p className="text-xs leading-relaxed text-slate-600">
              Speak or type in <strong>English, Hindi, or Marathi</strong> to find routes, check
              next bus timings, compare estimated fares, and listen to spoken journey guidance.
            </p>
            <Link
              to="/assistant"
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-teal-700 hover:text-teal-900"
            >
              Open AI Assistant <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </div>

        <div className="lg:col-span-7">
          <CorridorMap
            stops={networkStops}
            shelters={shelters}
            showShelters={true}
            originStop={originStop}
            destinationStop={destStop}
            heightClass="h-[430px]"
          />
        </div>
      </div>

      {/* Connected Mobility Network Routes Directory */}
      {demoNetwork && demoNetwork.routes.length > 0 && (
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-lg font-bold text-navy-900">
                City Mobility Network ({demoNetwork.route_count} Bus Routes)
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Scheduled bus timings and estimated distance-based fares across{" "}
                {demoNetwork.connected_stops_count} connected stops
              </p>
            </div>
            <Link
              to="/map"
              className="text-xs font-semibold text-teal-700 hover:text-teal-900"
            >
              Explore Corridor Map →
            </Link>
          </div>

          <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
            {demoNetwork.routes.map((rt) => (
              <div
                key={rt.route_id}
                className="rounded-xl border border-slate-200 bg-slate-50/50 p-4 space-y-2 text-xs hover:border-teal-300 transition-colors"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1.5 rounded-md bg-navy-900 px-2 py-0.5 font-bold text-white">
                    <Bus className="h-3.5 w-3.5" />
                    {formatRouteShort(rt.route_id)}
                  </span>
                  <span className="text-[11px] font-medium text-slate-500">
                    {rt.stop_count} stops • {rt.total_distance_km} km
                  </span>
                </div>
                <div className="font-semibold text-navy-900">{rt.route_name}</div>
                <div className="flex items-center justify-between text-[11px] text-slate-600">
                  <span>Est. {rt.estimated_duration_minutes} min • Every {rt.frequency_minutes} min</span>
                  <span className="font-semibold text-teal-800">{rt.next_bus_display}</span>
                </div>
              </div>
            ))}
          </div>

          {/* Estimated Distance Fare Guide */}
          <div className="flex flex-wrap items-center gap-2 border-t border-slate-100 pt-3 text-xs">
            <span className="font-semibold text-slate-700">Estimated Fare Slabs:</span>
            {demoNetwork.fare_slabs.map((sl) => (
              <span
                key={sl.label}
                className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-slate-700"
              >
                {sl.label}: <strong className="text-navy-900">₹{Math.round(sl.fare_inr)}</strong>
              </span>
            ))}
          </div>
        </section>
      )}

      {/* Accessible Travel & Data Transparency Shortcuts */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-2">
          <div className="flex items-center gap-2 text-sm font-bold text-navy-900">
            <Accessibility className="h-5 w-5 text-teal-700" />
            Inclusive &amp; Accessible Commuting
          </div>
          <p className="text-xs leading-relaxed text-slate-600">
            Tailor routes for seniors, students, limited walking preferences, and wheelchair users.
            Stop shelter presence and vehicle wheelchair accessibility are tracked separately and
            reported honestly.
          </p>
          <Link
            to="/accessibility"
            className="inline-flex items-center gap-1 text-xs font-semibold text-teal-700 hover:underline"
          >
            Explore Accessibility Features <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-2">
          <div className="flex items-center gap-2 text-sm font-bold text-navy-900">
            <Database className="h-5 w-5 text-teal-700" />
            Data Sources &amp; Verification Status
          </div>
          <p className="text-xs leading-relaxed text-slate-600">
            Review the exact provenance of Chhatrapati Sambhajinagar GIS bus stop and shelter
            datasets, configured bus timings, estimated fare tiers, and ongoing field verification.
          </p>
          <Link
            to="/data-sources"
            className="inline-flex items-center gap-1 text-xs font-semibold text-teal-700 hover:underline"
          >
            View Data Sources <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      </div>
    </div>
  );
}
