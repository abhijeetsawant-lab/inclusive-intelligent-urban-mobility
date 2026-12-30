import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Accessibility,
  AlertTriangle,
  ArrowRight,
  Bus,
  Info,
  MapPin,
  Shield,
} from "lucide-react";
import { StatusBadge } from "../components/StatusBadge";
import { StopAutocomplete } from "../components/StopAutocomplete";
import { useLanguage } from "../hooks/useLanguage";
import { mobilityApi } from "../services/api";
import type { AccessibilityOverview, Stop, StopAccessibilityDetail } from "../types/mobility";

export function AccessibilityPage() {
  const { t } = useLanguage();
  const [overview, setOverview] = useState<AccessibilityOverview | null>(null);
  const [networkStops, setNetworkStops] = useState<Stop[]>([]);
  const [selectedStop, setSelectedStop] = useState<Stop | null>(null);
  const [detail, setDetail] = useState<StopAccessibilityDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      mobilityApi.getAccessibilityOverview(),
      mobilityApi.getStops({ demoOnly: true, limit: 30 }).catch(() => [] as Stop[]),
      mobilityApi.getStops({ pilotOnly: true, limit: 20 }),
    ])
      .then(([ov, connected, pilots]) => {
        setOverview(ov);
        const list = connected.length > 0 ? connected : pilots;
        setNetworkStops(list);
        if (list.length > 0) setSelectedStop(list[0]);
      })
      .catch(() => setError("Failed to load accessibility information right now."));
  }, []);

  useEffect(() => {
    if (!selectedStop) return;
    mobilityApi
      .getStopAccessibility(selectedStop.id)
      .then(setDetail)
      .catch(() => setError("Failed to load stop accessibility details."));
  }, [selectedStop]);

  return (
    <div className="space-y-6">
      {/* Header */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <div className="flex items-center gap-2">
              <Accessibility className="h-6 w-6 text-teal-700" aria-hidden="true" />
              <h1 className="text-2xl font-bold text-navy-900">{t("accessibilityTitle")}</h1>
            </div>
            <p className="mt-1 text-sm text-slate-600">{t("accessibilitySubtitle")}</p>
          </div>
          <Link
            to="/planner"
            className="inline-flex items-center gap-1.5 rounded-xl bg-teal-700 px-4 py-2.5 text-xs font-bold text-white hover:bg-teal-800 transition-colors min-h-[40px] self-start"
          >
            Plan Accessible Journey <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-xs">
          <span className="font-semibold text-navy-900">Verification Legend:</span>
          <StatusBadge status="VERIFIED_AVAILABLE" />
          <StatusBadge status="VERIFIED_UNAVAILABLE" />
          <StatusBadge status="UNKNOWN" />
          <span className="text-slate-600 flex items-center gap-1">
            <Info className="h-3.5 w-3.5 text-teal-700 shrink-0" />
            Wheelchair ramps, seating, and step-free access are tracked separately from physical
            shelters and are never assumed.
          </span>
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

      {overview && (
        <>
          {/* Metrics */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
              <div className="text-xs font-medium text-slate-500">Stops with Bus Shelter</div>
              <div className="mt-1 text-2xl font-bold text-emerald-800">
                {overview.stops_with_matched_shelter}
                <span className="text-sm font-normal text-slate-500">
                  {" "}
                  / {overview.total_stops}
                </span>
              </div>
              <div className="mt-0.5 text-[11px] text-slate-500">
                Matched from {overview.total_shelters_imported} GIS shelters (≤ 100 m)
              </div>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
              <div className="text-xs font-medium text-slate-500">Verified Wheelchair Stops</div>
              <div className="mt-1 text-2xl font-bold text-navy-900">
                {overview.verified_wheelchair_stops}
              </div>
              <div className="mt-0.5 text-[11px] text-amber-800 font-medium">
                Pending field verification
              </div>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
              <div className="text-xs font-medium text-slate-500">Verified Step-Free Stops</div>
              <div className="mt-1 text-2xl font-bold text-navy-900">
                {overview.verified_step_free_stops}
              </div>
              <div className="mt-0.5 text-[11px] text-amber-800 font-medium">
                Pending field verification
              </div>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
              <div className="text-xs font-medium text-slate-500">Verified Low-Floor Routes</div>
              <div className="mt-1 text-2xl font-bold text-navy-900">
                {overview.verified_vehicle_accessibility_routes}
              </div>
              <div className="mt-0.5 text-[11px] text-amber-800 font-medium">
                Vehicle ramps not yet verified
              </div>
            </div>
          </div>

          {/* Supported Commuter Profiles */}
          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
            <h2 className="text-base font-bold text-navy-900">Commuter Accessibility Profiles</h2>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
              {overview.profiles.map((p) => (
                <div
                  key={p.id}
                  className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 flex flex-col justify-between space-y-2"
                >
                  <div className="space-y-1">
                    <div className="text-sm font-bold text-navy-900">{p.name}</div>
                    <p className="text-xs text-slate-600 leading-relaxed">{p.focus}</p>
                  </div>
                  <div className="text-[11px] font-semibold text-teal-800 pt-1">
                    Default walk limit: {p.default_max_walking_m} m
                  </div>
                </div>
              ))}
            </div>
          </section>

          {/* Important Transparency Note */}
          <section className="rounded-2xl border border-amber-200 bg-amber-50 p-5 space-y-2">
            <h2 className="text-sm font-bold text-amber-950 flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 text-amber-700" />
              Current Accessibility Data Coverage
            </h2>
            <ul className="list-disc pl-5 text-xs text-amber-950 space-y-1">
              {overview.limitations.map((lim, i) => (
                <li key={i}>{lim}</li>
              ))}
            </ul>
          </section>
        </>
      )}

      {/* Interactive Stop Accessibility Lookup */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="lg:col-span-4 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm space-y-4">
          <StopAutocomplete
            id="acc-stop-search"
            label="Inspect Any Bus Stop"
            selectedStop={selectedStop}
            onSelect={setSelectedStop}
            fallbackSuggestions={networkStops}
          />
          {networkStops.length > 0 && (
            <div className="space-y-1.5 border-t border-slate-100 pt-3 max-h-[340px] overflow-y-auto">
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                Connected Bus Stops
              </h3>
              {networkStops.map((st) => (
                <button
                  key={st.id}
                  type="button"
                  onClick={() => setSelectedStop(st)}
                  className={`w-full rounded-xl border px-3 py-2.5 text-left text-xs font-semibold transition-colors flex items-center justify-between ${
                    selectedStop?.id === st.id
                      ? "border-teal-700 bg-teal-50 text-teal-950"
                      : "border-slate-200 hover:bg-slate-50 text-navy-900"
                  }`}
                >
                  <span>{st.name}</span>
                  {st.matched_shelters && st.matched_shelters.length > 0 && (
                    <Shield className="h-3.5 w-3.5 text-emerald-700 shrink-0" />
                  )}
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="lg:col-span-8 space-y-5">
          {detail && (
            <>
              <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="text-base font-bold text-navy-900 flex items-center gap-2">
                    <MapPin className="h-4 w-4 text-teal-700" />
                    Stop Facilities — {detail.stop.name}
                  </h2>
                  <StatusBadge status={detail.stop.verification_status} label="GIS Verified" />
                </div>
                <div className="mt-4 divide-y divide-slate-100">
                  {detail.stop_accessibility.map((feat) => (
                    <div
                      key={feat.feature_name}
                      className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm"
                    >
                      <div>
                        <div className="font-semibold capitalize text-navy-900">
                          {feat.feature_name.replace(/_/g, " ")}
                        </div>
                        <div className="text-xs text-slate-500">
                          {feat.verification_source
                            ? `Source: ${feat.verification_source}`
                            : feat.notes || "Not yet verified in the current dataset."}
                        </div>
                      </div>
                      <StatusBadge status={feat.feature_status} />
                    </div>
                  ))}
                </div>
              </section>

              <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                <h2 className="text-base font-bold text-navy-900 flex items-center gap-2">
                  <Bus className="h-4 w-4 text-teal-700" />
                  Bus Vehicle Accessibility (Tracked Separately)
                </h2>
                <p className="mt-1 text-xs text-slate-600">{detail.vehicle_accessibility_note}</p>
                {Object.keys(detail.routes_vehicle_accessibility).length === 0 ? (
                  <div className="mt-3 rounded-xl border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-950">
                    Wheelchair ramp and low-floor bus accessibility information has not been
                    independently verified for vehicles serving this stop (<strong>UNKNOWN</strong>).
                  </div>
                ) : (
                  Object.entries(detail.routes_vehicle_accessibility).map(([routeLabel, feats]) => (
                    <div key={routeLabel} className="mt-4">
                      <h3 className="text-xs font-bold uppercase tracking-wider text-teal-800">
                        {routeLabel}
                      </h3>
                      <div className="mt-2 divide-y divide-slate-100">
                        {feats.map((feat) => (
                          <div
                            key={feat.feature_name}
                            className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-sm"
                          >
                            <span className="font-medium capitalize text-navy-900">
                              {feat.feature_name.replace(/_/g, " ")}
                            </span>
                            <StatusBadge status={feat.feature_status} />
                          </div>
                        ))}
                      </div>
                    </div>
                  ))
                )}
              </section>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
