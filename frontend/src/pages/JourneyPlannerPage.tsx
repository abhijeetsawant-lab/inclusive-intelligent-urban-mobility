import React, { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  AlertCircle,
  AlertTriangle,
  ArrowLeftRight,
  Database,
  History,
  Loader2,
  MapPin,
  MessageSquareText,
  Scale,
  Search,
  SlidersHorizontal,
} from "lucide-react";
import { CorridorMap } from "../components/CorridorMap";
import { JourneyCard } from "../components/JourneyCard";
import { StatusBadge } from "../components/StatusBadge";
import { StopAutocomplete } from "../components/StopAutocomplete";
import { useLanguage } from "../hooks/useLanguage";
import { ApiError, mobilityApi } from "../services/api";
import type {
  AccessibilityPreferences,
  BusShelter,
  CommuterProfile,
  JourneyOption,
  JourneySearchResponse,
  Stop,
} from "../types/mobility";
import { formatRouteLabel, formatTagLabel } from "../utils/formatters";

const PROFILES: CommuterProfile[] = [
  "regular",
  "student",
  "elderly",
  "limited_walking",
  "wheelchair",
];

interface RecentJourneyEntry {
  originId: number;
  originName: string;
  destId: number;
  destName: string;
  routeLabel: string;
  fareLabel: string;
  searchedAt: string;
}

const RECENT_STORAGE_KEY = "ium_recent_journeys_v1";

function loadRecentJourneys(): RecentJourneyEntry[] {
  try {
    const raw = window.localStorage.getItem(RECENT_STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed.slice(0, 5).map((item: RecentJourneyEntry) => ({
      ...item,
      routeLabel: formatRouteLabel(item.routeLabel),
    }));
  } catch {
    return [];
  }
}

function saveRecentJourney(entry: RecentJourneyEntry): RecentJourneyEntry[] {
  const existing = loadRecentJourneys().filter(
    (item) => !(item.originId === entry.originId && item.destId === entry.destId)
  );
  const next = [entry, ...existing].slice(0, 5);
  try {
    window.localStorage.setItem(RECENT_STORAGE_KEY, JSON.stringify(next));
  } catch {
    // ignore storage errors
  }
  return next;
}

const POPULAR_ROUTES: { label: string; originExt: string; destExt: string }[] = [
  { label: "Mill Corner → University Gate", originExt: "3624", destExt: "2991" },
  { label: "University Gate → Mill Corner", originExt: "2991", destExt: "3624" },
  { label: "Mill Corner → CIDCO Bus Stand", originExt: "3624", destExt: "2938" },
  { label: "CIDCO → University Gate", originExt: "2938", destExt: "2991" },
  { label: "Railway Station → Chikalthana", originExt: "3293", destExt: "2929" },
];

export function JourneyPlannerPage() {
  const { t } = useLanguage();
  const [searchParams] = useSearchParams();
  const [networkStops, setNetworkStops] = useState<Stop[]>([]);
  const [shelters, setShelters] = useState<BusShelter[]>([]);
  const [loadingInit, setLoadingInit] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [originStop, setOriginStop] = useState<Stop | null>(null);
  const [destStop, setDestStop] = useState<Stop | null>(null);
  const [departureTime, setDepartureTime] = useState<string>("");
  const [showPrefs, setShowPrefs] = useState(true);
  const [preferences, setPreferences] = useState<AccessibilityPreferences>({
    commuter_profile: "regular",
    max_walking_meters: 500,
    avoid_transfers: false,
    require_step_free: false,
    require_wheelchair_access: false,
    prefer_sheltered_boarding: false,
  });

  const [searching, setSearching] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [result, setResult] = useState<JourneySearchResponse | null>(null);
  const [selectedJourney, setSelectedJourney] = useState<JourneyOption | null>(null);
  const [recentJourneys, setRecentJourneys] = useState<RecentJourneyEntry[]>(() =>
    typeof window !== "undefined" ? loadRecentJourneys() : []
  );

  useEffect(() => {
    let mounted = true;
    setLoadingInit(true);
    Promise.all([
      mobilityApi.getStops({ demoOnly: true, limit: 40 }).catch(() => [] as Stop[]),
      mobilityApi.getStops({ pilotOnly: true, limit: 20 }),
      mobilityApi.getStops({ limit: 30 }),
      mobilityApi.getShelters().catch(() => [] as BusShelter[]),
    ])
      .then(([demoStops, pilots, topStops, sh]) => {
        if (!mounted) return;
        const primaryList =
          demoStops.length > 0 ? demoStops : pilots.length > 0 ? pilots : topStops;
        setNetworkStops(primaryList);
        setShelters(sh);
        setLoadError(null);

        const qOrigin = searchParams.get("origin");
        const qDest = searchParams.get("destination");
        const allLoaded = [...demoStops, ...pilots, ...topStops];

        const findByExt = (ext: string) => allLoaded.find((s) => s.external_stop_id === ext);

        if (qOrigin) {
          const foundO = allLoaded.find((s) => String(s.id) === qOrigin);
          if (foundO) setOriginStop(foundO);
        } else {
          setOriginStop(findByExt("3624") || primaryList[0] || null);
        }

        if (qDest) {
          const foundD = allLoaded.find((s) => String(s.id) === qDest);
          if (foundD) setDestStop(foundD);
        } else {
          setDestStop(findByExt("2991") || primaryList[primaryList.length - 1] || null);
        }
      })
      .catch(() => {
        if (!mounted) return;
        setLoadError(
          "Could not load bus stops from the transit server. Please verify the service is running."
        );
      })
      .finally(() => {
        if (mounted) setLoadingInit(false);
      });
    return () => {
      mounted = false;
    };
  }, [searchParams]);

  const handleProfileChange = (profile: CommuterProfile) => {
    setPreferences((prev) => ({
      ...prev,
      commuter_profile: profile,
      require_wheelchair_access: profile === "wheelchair" ? true : prev.require_wheelchair_access,
      require_step_free:
        profile === "wheelchair" || profile === "elderly" ? true : prev.require_step_free,
      prefer_sheltered_boarding: profile === "elderly" ? true : prev.prefer_sheltered_boarding,
      max_walking_meters:
        profile === "limited_walking"
          ? 250
          : profile === "elderly"
          ? 350
          : profile === "wheelchair"
          ? 300
          : prev.max_walking_meters,
    }));
  };

  const handleSwapStops = () => {
    const prevOrigin = originStop;
    setOriginStop(destStop);
    setDestStop(prevOrigin);
  };

  const executeSearch = async (orig: Stop, dest: Stop) => {
    setSearchError(null);
    setResult(null);
    setSelectedJourney(null);
    setSearching(true);

    try {
      const response = await mobilityApi.searchJourneys({
        origin_stop_id: orig.id,
        destination_stop_id: dest.id,
        departure_time: departureTime || null,
        preferences,
      });
      setResult(response);
      if (response.journeys.length > 0) {
        const top = response.journeys[0];
        setSelectedJourney(top);
        const updated = saveRecentJourney({
          originId: orig.id,
          originName: orig.name,
          destId: dest.id,
          destName: dest.name,
          routeLabel: formatRouteLabel(top.route_number),
          fareLabel:
            top.fare.amount !== null && top.fare.amount !== undefined
              ? `₹${Math.round(top.fare.amount)}`
              : "—",
          searchedAt: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        });
        setRecentJourneys(updated);
      }
    } catch (err) {
      if (err instanceof ApiError) {
        setSearchError(err.message);
      } else {
        setSearchError("Unable to search journeys right now. Please try again shortly.");
      }
    } finally {
      setSearching(false);
    }
  };

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!originStop || !destStop) {
      setSearchError("Please select both a starting stop and destination stop.");
      return;
    }
    await executeSearch(originStop, destStop);
  };

  const applyPreset = (originExt: string, destExt: string) => {
    const orig = networkStops.find((s) => s.external_stop_id === originExt);
    const dest = networkStops.find((s) => s.external_stop_id === destExt);
    if (orig && dest) {
      setOriginStop(orig);
      setDestStop(dest);
      void executeSearch(orig, dest);
    }
  };

  const handleRecentClick = (item: RecentJourneyEntry) => {
    const orig = networkStops.find((s) => s.id === item.originId);
    const dest = networkStops.find((s) => s.id === item.destId);
    if (orig && dest) {
      setOriginStop(orig);
      setDestStop(dest);
      void executeSearch(orig, dest);
    }
  };

  const availablePresets = POPULAR_ROUTES.filter(
    (p) =>
      networkStops.some((s) => s.external_stop_id === p.originExt) &&
      networkStops.some((s) => s.external_stop_id === p.destExt)
  );

  return (
    <div className="space-y-6">
      {/* Clean Page Header */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="max-w-2xl">
            <h1 className="text-2xl font-bold tracking-tight text-navy-900 sm:text-3xl">
              {t("plannerTitle")}
            </h1>
            <p className="mt-1 text-sm text-slate-600">{t("plannerSubtitle")}</p>
          </div>
          <Link
            to="/assistant"
            className="inline-flex items-center justify-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-4 py-2.5 text-sm font-semibold text-navy-900 hover:border-teal-600 hover:bg-teal-50 hover:text-teal-900 transition-colors min-h-[44px]"
          >
            <MessageSquareText className="h-4 w-4 text-teal-700" aria-hidden="true" />
            Ask AI Assistant
          </Link>
        </div>

        {/* Popular Routes */}
        {availablePresets.length > 0 && (
          <div className="flex flex-wrap items-center gap-2 border-t border-slate-100 pt-3 text-xs">
            <span className="font-semibold text-slate-500">Popular routes:</span>
            {availablePresets.map((p) => (
              <button
                key={p.label}
                type="button"
                onClick={() => applyPreset(p.originExt, p.destExt)}
                className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1.5 font-medium text-slate-700 hover:border-teal-600 hover:bg-teal-50 hover:text-teal-900 transition-colors"
              >
                {p.label}
              </button>
            ))}
          </div>
        )}

        {/* Recent Searches */}
        {recentJourneys.length > 0 && (
          <div className="flex flex-wrap items-center gap-2 border-t border-slate-100 pt-3 text-xs">
            <span className="inline-flex items-center gap-1 font-semibold text-slate-500">
              <History className="h-3.5 w-3.5 text-teal-700" /> Recent searches:
            </span>
            {recentJourneys.map((item) => (
              <button
                key={`${item.originId}-${item.destId}`}
                type="button"
                onClick={() => handleRecentClick(item)}
                className="rounded-full border border-teal-200 bg-teal-50/60 px-3 py-1 font-medium text-teal-900 hover:bg-teal-100"
              >
                {item.originName} → {item.destName} ({item.routeLabel}, {item.fareLabel})
              </button>
            ))}
            <button
              type="button"
              onClick={() => {
                setRecentJourneys([]);
                try {
                  window.localStorage.removeItem(RECENT_STORAGE_KEY);
                } catch {
                  // ignore
                }
              }}
              className="text-[11px] text-slate-500 underline hover:text-slate-800 ml-auto"
            >
              Clear
            </button>
          </div>
        )}
      </section>

      {loadError && (
        <div
          role="alert"
          className="rounded-xl border border-rose-200 bg-rose-50 p-5 text-sm text-rose-900 flex items-start gap-3"
        >
          <AlertCircle className="h-5 w-5 text-rose-700 shrink-0 mt-0.5" />
          <div>
            <h2 className="font-bold">{t("backendOfflineTitle")}</h2>
            <p className="mt-1">{loadError}</p>
          </div>
        </div>
      )}

      {!loadingInit && !loadError && networkStops.length === 0 && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-6 text-sm text-amber-950">
          <div className="flex items-start gap-3">
            <Database className="h-6 w-6 text-amber-700 shrink-0 mt-0.5" />
            <div className="space-y-2">
              <h2 className="text-base font-bold">{t("noDataTitle")}</h2>
              <p>{t("noDataDesc")}</p>
              <Link
                to="/data-sources"
                className="inline-flex items-center gap-1.5 rounded-lg bg-navy-900 px-4 py-2 text-xs font-semibold text-white hover:bg-navy-800"
              >
                View Data Sources
              </Link>
            </div>
          </div>
        </div>
      )}

      {/* Main Split View: Search Card + Interactive Map */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <form
          onSubmit={handleSearch}
          className="lg:col-span-5 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-5"
        >
          <div className="space-y-3">
            <StopAutocomplete
              id="origin-autocomplete"
              label={t("originLabel")}
              selectedStop={originStop}
              onSelect={setOriginStop}
              fallbackSuggestions={networkStops}
              disabled={loadingInit || networkStops.length === 0}
            />

            <div className="flex items-center justify-between gap-2">
              <span className="text-[11px] text-slate-400">
                Select from 25 connected bus stops or search all 993 GIS stops
              </span>
              <button
                type="button"
                onClick={handleSwapStops}
                disabled={!originStop && !destStop}
                aria-label={t("swapStops")}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-50 shrink-0"
              >
                <ArrowLeftRight className="h-3.5 w-3.5 text-teal-700" aria-hidden="true" />
                Swap
              </button>
            </div>

            <StopAutocomplete
              id="destination-autocomplete"
              label={t("destinationLabel")}
              selectedStop={destStop}
              onSelect={setDestStop}
              fallbackSuggestions={networkStops}
              disabled={loadingInit || networkStops.length === 0}
            />

            <div>
              <label
                htmlFor="departure-time"
                className="block text-sm font-semibold text-navy-900 mb-1.5"
              >
                {t("departureTimeLabel")} <span className="font-normal text-slate-400">(optional)</span>
              </label>
              <input
                id="departure-time"
                type="time"
                value={departureTime}
                onChange={(e) => setDepartureTime(e.target.value)}
                className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-navy-900 min-h-[44px]"
              />
            </div>
          </div>

          {/* Commuter Profile */}
          <fieldset className="space-y-2">
            <legend className="text-sm font-semibold text-navy-900">
              {t("commuterProfileLabel")}
            </legend>
            <div className="grid grid-cols-2 gap-2">
              {PROFILES.map((prof) => (
                <button
                  key={prof}
                  type="button"
                  onClick={() => handleProfileChange(prof)}
                  aria-pressed={preferences.commuter_profile === prof}
                  className={`rounded-xl border px-3 py-2 text-left text-xs font-semibold transition-colors min-h-[40px] ${
                    preferences.commuter_profile === prof
                      ? "border-teal-700 bg-teal-50 text-teal-900"
                      : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                  }`}
                >
                  {t(`profile_${prof}`)}
                </button>
              ))}
            </div>
          </fieldset>

          {/* Accessibility Preferences */}
          <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-3">
            <button
              type="button"
              onClick={() => setShowPrefs((v) => !v)}
              className="flex w-full items-center justify-between text-xs font-bold text-navy-900"
            >
              <span className="flex items-center gap-2">
                <SlidersHorizontal className="h-4 w-4 text-teal-700" aria-hidden="true" />
                {t("accessibilityPrefsTitle")}
              </span>
              <span className="text-teal-700 font-semibold">{showPrefs ? "Hide" : "Show"}</span>
            </button>

            {showPrefs && (
              <div className="space-y-3 pt-1">
                <div>
                  <label
                    htmlFor="max-walk-input"
                    className="block text-xs font-medium text-slate-700 mb-1"
                  >
                    {t("maxWalkingLabel")}:{" "}
                    <strong>{preferences.max_walking_meters ?? 500} m</strong>
                  </label>
                  <input
                    id="max-walk-input"
                    type="range"
                    min={100}
                    max={1500}
                    step={50}
                    value={preferences.max_walking_meters ?? 500}
                    onChange={(e) =>
                      setPreferences((p) => ({
                        ...p,
                        max_walking_meters: Number(e.target.value),
                      }))
                    }
                    className="w-full accent-teal-700"
                  />
                </div>

                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 text-xs text-slate-700">
                  {(
                    [
                      ["require_wheelchair_access", t("requireWheelchair")],
                      ["require_step_free", t("requireStepFree")],
                      ["prefer_sheltered_boarding", t("preferShelter")],
                      ["avoid_transfers", t("avoidTransfers")],
                    ] as const
                  ).map(([field, label]) => (
                    <label key={field} className="flex items-center gap-2 cursor-pointer py-0.5">
                      <input
                        type="checkbox"
                        checked={Boolean(preferences[field])}
                        onChange={(e) =>
                          setPreferences((p) => ({ ...p, [field]: e.target.checked }))
                        }
                        className="h-4 w-4 rounded border-slate-300 text-teal-700 focus:ring-teal-600"
                      />
                      <span>{label}</span>
                    </label>
                  ))}
                </div>
              </div>
            )}
          </div>

          {searchError && (
            <div
              role="alert"
              className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs text-rose-900"
            >
              {searchError}
            </div>
          )}

          <button
            type="submit"
            disabled={searching || !originStop || !destStop}
            className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-teal-700 px-4 py-3 text-sm font-bold text-white shadow-sm hover:bg-teal-800 disabled:opacity-50 transition-colors min-h-[48px]"
          >
            {searching ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                {t("searching")}
              </>
            ) : (
              <>
                <Search className="h-4 w-4" aria-hidden="true" />
                {t("searchButton")}
              </>
            )}
          </button>
        </form>

        {/* Live Map */}
        <div className="lg:col-span-7">
          <CorridorMap
            stops={networkStops}
            shelters={shelters}
            showShelters={true}
            selectedJourney={selectedJourney}
            originStop={originStop}
            destinationStop={destStop}
            heightClass="h-[540px]"
          />
        </div>
      </div>

      {/* Results Section */}
      {result && (
        <section aria-live="polite" className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-xl font-bold text-navy-900">
              {t("resultsHeading")}
              {result.journeys.length > 0
                ? ` (${result.journeys.length} Option${result.journeys.length > 1 ? "s" : ""})`
                : ""}
            </h2>
            {result.journeys.length > 0 && (
              <StatusBadge status="AVAILABLE" label="Bus Timings Available" />
            )}
          </div>

          {/* Route Comparison Summary Table when multiple options exist */}
          {result.journeys.length > 1 && (
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3 overflow-x-auto">
              <div className="flex items-center gap-2 text-sm font-bold text-navy-900">
                <Scale className="h-4 w-4 text-teal-700" />
                Compare Journey Options
              </div>
              <table className="w-full text-left text-xs border-collapse">
                <thead>
                  <tr className="border-b border-slate-200 text-slate-500">
                    <th className="py-2 pr-3 font-semibold">Route</th>
                    <th className="py-2 px-3 font-semibold">Transfers</th>
                    <th className="py-2 px-3 font-semibold">Distance</th>
                    <th className="py-2 px-3 font-semibold">Est. Travel Time</th>
                    <th className="py-2 px-3 font-semibold">Est. Fare</th>
                    <th className="py-2 px-3 font-semibold">Next Bus</th>
                    <th className="py-2 px-3 font-semibold">Best For</th>
                    <th className="py-2 pl-3 font-semibold text-right">Map</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {result.journeys.map((opt) => {
                    const isActive = selectedJourney?.journey_id === opt.journey_id;
                    const optBadges = (opt.optimization_tags || [])
                      .filter((tg) => !/daily service/i.test(tg))
                      .map(formatTagLabel);

                    return (
                      <tr
                        key={`cmp-${opt.journey_id}`}
                        className={isActive ? "bg-teal-50/50" : "hover:bg-slate-50"}
                      >
                        <td className="py-2.5 pr-3 font-bold text-navy-900">
                          {formatRouteLabel(opt.route_number)}
                        </td>
                        <td className="py-2.5 px-3 text-slate-700">
                          {opt.transfers === 0 ? "Direct" : `${opt.transfers} transfer(s)`}
                        </td>
                        <td className="py-2.5 px-3 font-mono text-slate-700">
                          {opt.total_distance_km ?? "—"} km
                        </td>
                        <td className="py-2.5 px-3 text-slate-700">
                          <strong>
                            {opt.total_duration_minutes
                              ? `${Math.round(opt.total_duration_minutes)} min`
                              : "—"}
                          </strong>
                          {opt.time_breakdown
                            ? ` (${Math.round(opt.time_breakdown.total_journey_minutes)}m total)`
                            : ""}
                        </td>
                        <td className="py-2.5 px-3 font-bold text-teal-800">
                          {opt.fare.amount !== null && opt.fare.amount !== undefined
                            ? `₹${Math.round(opt.fare.amount)}`
                            : "—"}
                        </td>
                        <td className="py-2.5 px-3 text-slate-700">
                          {opt.next_demo_bus_display || "—"}
                        </td>
                        <td className="py-2.5 px-3">
                          <div className="flex flex-wrap gap-1">
                            {optBadges.map((tg) => (
                              <span
                                key={tg}
                                className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-700"
                              >
                                {tg}
                              </span>
                            ))}
                          </div>
                        </td>
                        <td className="py-2.5 pl-3 text-right">
                          <button
                            type="button"
                            onClick={() => setSelectedJourney(opt)}
                            className={`rounded-lg px-2.5 py-1 text-[11px] font-semibold border ${
                              isActive
                                ? "bg-teal-700 text-white border-teal-700"
                                : "bg-white text-navy-900 border-slate-300 hover:bg-slate-100"
                            }`}
                          >
                            {isActive ? "Selected" : "Show"}
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}

          {result.journeys.length > 0 ? (
            <div className="space-y-4">
              {result.journeys.map((journey) => (
                <JourneyCard
                  key={journey.journey_id}
                  journey={journey}
                  isSelected={selectedJourney?.journey_id === journey.journey_id}
                  onSelect={() => setSelectedJourney(journey)}
                />
              ))}
            </div>
          ) : (
            /* Clean Unconnected Stop Card */
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-5">
              <div className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-950">
                <AlertTriangle className="h-5 w-5 text-amber-700 shrink-0 mt-0.5" />
                <div className="space-y-1">
                  <div className="font-bold">No Direct or Transfer Route Found</div>
                  <p className="text-xs leading-relaxed">
                    These bus stops exist in the Chhatrapati Sambhajinagar GIS directory, but no
                    connected bus route is currently available between them in the mobility network.
                  </p>
                </div>
              </div>

              {result.gis_context && (
                <>
                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                    <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5">
                      <div className="text-xs font-semibold text-slate-500">
                        Straight-Line Distance
                      </div>
                      <div className="mt-1 text-lg font-bold text-navy-900">
                        {result.gis_context.straight_line_distance_km} km
                      </div>
                    </div>
                    <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5">
                      <div className="text-xs font-semibold text-slate-500">Estimated Fare</div>
                      <div className="mt-1 text-sm font-semibold text-slate-700">
                        {result.gis_context.fare_message}
                      </div>
                    </div>
                    <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5">
                      <div className="text-xs font-semibold text-slate-500">Bus Timings</div>
                      <div className="mt-1 text-sm font-semibold text-slate-700">
                        Not available for this stop pair
                      </div>
                    </div>
                  </div>

                  {result.gis_context.accessibility_warnings.length > 0 && (
                    <div className="space-y-2">
                      {result.gis_context.accessibility_warnings.map((w, idx) => (
                        <div
                          key={idx}
                          role="alert"
                          className="flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-950"
                        >
                          <AlertTriangle className="h-4 w-4 text-amber-700 shrink-0 mt-0.5" />
                          <span>{w}</span>
                        </div>
                      ))}
                    </div>
                  )}

                  <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                    {[
                      {
                        label: "Origin Stop",
                        stop: result.origin_stop,
                        feats: result.gis_context.origin_accessibility,
                      },
                      {
                        label: "Destination Stop",
                        stop: result.destination_stop,
                        feats: result.gis_context.destination_accessibility,
                      },
                    ].map(
                      (item) =>
                        item.stop && (
                          <div
                            key={item.label}
                            className="rounded-xl border border-slate-200 p-4 space-y-2"
                          >
                            <div className="flex items-center justify-between gap-2">
                              <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
                                {item.label}
                              </span>
                              <StatusBadge status={item.stop.verification_status} label="GIS Verified" />
                            </div>
                            <div className="font-bold text-navy-900 flex items-center gap-1.5">
                              <MapPin className="h-4 w-4 text-teal-700" />
                              {item.stop.name}
                            </div>
                            <div className="divide-y divide-slate-100 pt-1">
                              {item.feats.slice(0, 4).map((f) => (
                                <div
                                  key={f.feature_name}
                                  className="flex items-center justify-between py-1.5 text-xs"
                                >
                                  <span className="capitalize text-slate-600">
                                    {f.feature_name.replace(/_/g, " ")}
                                  </span>
                                  <StatusBadge status={f.feature_status} />
                                </div>
                              ))}
                            </div>
                          </div>
                        )
                    )}
                  </div>
                </>
              )}
            </div>
          )}
        </section>
      )}
    </div>
  );
}
