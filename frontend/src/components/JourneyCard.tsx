import React, { useState } from "react";
import {
  Accessibility,
  AlertTriangle,
  ArrowRightLeft,
  Bus,
  ChevronDown,
  ChevronUp,
  Clock,
  IndianRupee,
  MapPin,
  ShieldCheck,
} from "lucide-react";
import { useLanguage } from "../hooks/useLanguage";
import type { JourneyOption } from "../types/mobility";
import {
  cleanCommuterCopy,
  formatRouteLabel,
  formatRouteShort,
  formatTagLabel,
} from "../utils/formatters";
import { StatusBadge } from "./StatusBadge";

interface JourneyCardProps {
  journey: JourneyOption;
  isSelected?: boolean;
  onSelect?: () => void;
}

const TAG_STYLE: Record<string, string> = {
  "Fewest Transfers": "bg-teal-50 text-teal-800 border-teal-200",
  "Fastest Journey": "bg-sky-50 text-sky-800 border-sky-200",
  "Lowest Fare": "bg-emerald-50 text-emerald-800 border-emerald-200",
  "Shortest Distance": "bg-indigo-50 text-indigo-800 border-indigo-200",
};

const LEG_COLORS = [
  {
    badge: "bg-teal-700 text-white",
    spine: "bg-teal-500",
    dot: "bg-teal-700 ring-teal-100",
    panel: "border-slate-200 bg-white",
  },
  {
    badge: "bg-blue-700 text-white",
    spine: "bg-blue-500",
    dot: "bg-blue-700 ring-blue-100",
    panel: "border-slate-200 bg-white",
  },
  {
    badge: "bg-indigo-700 text-white",
    spine: "bg-indigo-500",
    dot: "bg-indigo-700 ring-indigo-100",
    panel: "border-slate-200 bg-white",
  },
];

export function JourneyCard({ journey, isSelected, onSelect }: JourneyCardProps) {
  const { t } = useLanguage();
  const [expanded, setExpanded] = useState(true);

  const displayRoute = formatRouteLabel(journey.route_number);
  const fareRounded =
    journey.fare.amount !== null && journey.fare.amount !== undefined
      ? Math.round(journey.fare.amount)
      : null;

  const hasMultiLegTimeline = Boolean(journey.legs && journey.legs.length > 0);
  const transferDetails = journey.transfer_details || [];

  // Deduplicate formatted optimization badges
  const badges = Array.from(
    new Set(
      (journey.optimization_tags || [])
        .filter((tag) => !/daily service/i.test(tag))
        .map(formatTagLabel)
    )
  );

  const cleanReasons = journey.recommendation.reasons
    .map(cleanCommuterCopy)
    .filter((r) => r.length > 0 && !/fare not scored/i.test(r));

  const cleanWarnings = journey.accessibility.warnings.map(cleanCommuterCopy).filter(Boolean);

  return (
    <article
      className={`rounded-2xl border bg-white transition-all overflow-hidden ${
        isSelected
          ? "border-teal-600 ring-2 ring-teal-100 shadow-md"
          : "border-slate-200 shadow-sm hover:border-slate-300"
      }`}
    >
      <div className="p-5 sm:p-6">
        {/* Top Row: Hero Visual Hierarchy — Travel Time, Estimated Fare, Route & Transfers */}
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between border-b border-slate-100 pb-4">
          <div className="space-y-2">
            {/* Route badge + transfers + small option badges */}
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1.5 rounded-lg bg-navy-900 px-3 py-1 text-sm font-bold text-white">
                <Bus className="h-4 w-4" aria-hidden="true" />
                {displayRoute}
              </span>
              <span className="inline-flex items-center rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold text-slate-700">
                {journey.transfers === 0
                  ? "Direct"
                  : `${journey.transfers} Transfer${journey.transfers > 1 ? "s" : ""}`}
              </span>
              {badges.map((badge) => (
                <span
                  key={badge}
                  className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${
                    TAG_STYLE[badge] || "bg-slate-50 text-slate-700 border-slate-200"
                  }`}
                >
                  {badge}
                </span>
              ))}
            </div>

            {/* Origin → Destination & Distance */}
            <div className="text-sm text-slate-700">
              <span className="font-semibold text-navy-900">{journey.origin_stop.name}</span>
              <span className="mx-2 text-slate-400">→</span>
              <span className="font-semibold text-navy-900">{journey.destination_stop.name}</span>
            </div>

            <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-500">
              <span>{journey.stop_count} stops</span>
              {journey.total_distance_km !== null && journey.total_distance_km !== undefined && (
                <span>• {journey.total_distance_km} km</span>
              )}
              {journey.intermediate_stops.length > 0 && (
                <span>
                  • Via{" "}
                  {journey.intermediate_stops
                    .slice(0, 3)
                    .map((s) => s.name)
                    .join(", ")}
                  {journey.intermediate_stops.length > 3
                    ? ` +${journey.intermediate_stops.length - 3} more`
                    : ""}
                </span>
              )}
            </div>
          </div>

          {/* Right Hero Metrics: 1. Travel Time, 2. Estimated Fare */}
          <div className="flex flex-wrap items-center gap-4 sm:gap-5 sm:text-right shrink-0">
            <div>
              <div className="text-[11px] font-medium uppercase tracking-wider text-slate-500">
                {t("durationLabel")}
              </div>
              <div className="text-2xl font-bold tracking-tight text-navy-900">
                {journey.total_duration_minutes !== null &&
                journey.total_duration_minutes !== undefined
                  ? `${Math.round(journey.total_duration_minutes)} min`
                  : "Unavailable"}
              </div>
              {journey.time_breakdown && (
                <div className="text-[11px] text-slate-500">
                  {Math.round(journey.time_breakdown.total_journey_minutes)} min incl. wait
                </div>
              )}
            </div>

            <div className="h-10 w-px bg-slate-200 hidden sm:block" />

            <div>
              <div className="text-[11px] font-medium uppercase tracking-wider text-slate-500">
                {t("fareLabel")}
              </div>
              <div className="text-2xl font-bold tracking-tight text-teal-800">
                {fareRounded !== null ? `₹${fareRounded}` : "—"}
              </div>
              <div className="text-[11px] text-slate-500">
                {fareRounded !== null ? "Estimated" : "Not available"}
              </div>
            </div>

            {onSelect && (
              <button
                type="button"
                onClick={onSelect}
                className={`rounded-lg px-3.5 py-2 text-xs font-semibold border transition-colors min-h-[38px] ${
                  isSelected
                    ? "bg-teal-700 text-white border-teal-700"
                    : "bg-white text-navy-900 border-slate-300 hover:bg-slate-50"
                }`}
              >
                {isSelected ? "On Map" : "View on Map"}
              </button>
            )}
          </div>
        </div>

        {/* Bus Timings, Frequency, Fare Breakdown & Accessibility Summary */}
        <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {/* Bus Timings */}
          <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-3.5">
            <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-500">
              <Clock className="h-3.5 w-3.5 text-teal-700" aria-hidden="true" />
              Next Scheduled Bus
            </div>
            <div className="mt-1 text-sm font-bold text-navy-900">
              {journey.next_demo_bus_display ||
                (journey.schedule.schedule_available && journey.schedule.estimated_next_departure
                  ? journey.schedule.estimated_next_departure
                  : "Check timings")}
            </div>
            <div className="mt-0.5 text-[11px] text-slate-600">
              {journey.following_demo_bus_display
                ? `Following bus: ${journey.following_demo_bus_display}`
                : journey.schedule.first_departure && journey.schedule.last_departure
                ? `${journey.schedule.first_departure} – ${journey.schedule.last_departure}`
                : t("notLiveTracking")}
            </div>
          </div>

          {/* Service Frequency */}
          <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-3.5">
            <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-500">
              <Bus className="h-3.5 w-3.5 text-teal-700" aria-hidden="true" />
              Service Frequency
            </div>
            <div className="mt-1 text-sm font-bold text-navy-900">
              {journey.schedule.frequency_minutes
                ? `Every ${journey.schedule.frequency_minutes} minutes`
                : "Unavailable"}
            </div>
            <div className="mt-0.5 text-[11px] text-slate-600">
              {journey.schedule.first_departure && journey.schedule.last_departure
                ? `Hours: ${journey.schedule.first_departure} – ${journey.schedule.last_departure}`
                : "Scheduled timings"}
              {journey.schedule.service_days ? ` • ${journey.schedule.service_days}` : ""}
            </div>
          </div>

          {/* Time / Fare Breakdown */}
          <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-3.5">
            <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-500">
              <IndianRupee className="h-3.5 w-3.5 text-teal-700" aria-hidden="true" />
              Fare &amp; Time Breakdown
            </div>
            {journey.fare_breakdown && journey.fare_breakdown.legs.length > 0 ? (
              <div className="mt-1 space-y-0.5 text-xs text-slate-700">
                {journey.fare_breakdown.legs.map((fl) => (
                  <div key={`${fl.leg_number}-${fl.route_code}`} className="flex justify-between gap-2">
                    <span className="font-medium text-navy-900">
                      {formatRouteShort(fl.route_code)} ({fl.distance_km} km)
                    </span>
                    <span className="font-bold">₹{Math.round(fl.fare_inr)}</span>
                  </div>
                ))}
              </div>
            ) : (
              <div className="mt-1 text-xs text-slate-700">
                {fareRounded !== null ? `Estimated fare: ₹${fareRounded}` : journey.fare.display_text}
              </div>
            )}
            {journey.time_breakdown && (
              <div className="mt-1 text-[11px] text-slate-500">
                Wait {journey.time_breakdown.initial_wait_minutes}m • Ride{" "}
                {Math.round(journey.time_breakdown.in_vehicle_minutes)}m
                {journey.time_breakdown.transfer_wait_minutes > 0
                  ? ` • Transfer ${journey.time_breakdown.transfer_wait_minutes}m`
                  : ""}
              </div>
            )}
          </div>

          {/* Accessibility */}
          <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-3.5">
            <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-500">
              <Accessibility className="h-3.5 w-3.5 text-teal-700" aria-hidden="true" />
              {t("accessibilityLabel")}
            </div>
            <div className="mt-1.5">
              <StatusBadge status={journey.accessibility.compatibility_status} />
            </div>
            <div className="mt-1 text-[11px] text-slate-600 capitalize">
              Profile: {journey.accessibility.commuter_profile.replace("_", " ")} • Match{" "}
              {journey.recommendation.total_score}/100
            </div>
          </div>
        </div>

        {/* Cautionary Accessibility or Last-Service Alerts */}
        {(cleanWarnings.length > 0 || journey.schedule.last_service_warning) && (
          <div className="mt-4 space-y-2">
            {cleanWarnings.map((w, i) => (
              <div
                key={i}
                role="alert"
                className="flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-950"
              >
                <AlertTriangle className="h-4 w-4 shrink-0 text-amber-700 mt-0.5" />
                <span>{w}</span>
              </div>
            ))}
            {journey.schedule.last_service_warning && (
              <div
                role="alert"
                className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-900"
              >
                <AlertTriangle className="h-4 w-4 shrink-0 text-rose-700 mt-0.5" />
                <span>{cleanCommuterCopy(journey.schedule.last_service_warning)}</span>
              </div>
            )}
          </div>
        )}

        {/* Expand / Collapse Bar */}
        <div className="mt-4 flex items-center justify-between gap-2 border-t border-slate-100 pt-3">
          <span className="text-xs text-slate-500">
            Scheduled bus timings • Stop coordinates verified via GIS
          </span>
          <button
            type="button"
            onClick={() => setExpanded((prev) => !prev)}
            className="inline-flex shrink-0 items-center gap-1 text-xs font-semibold text-teal-700 hover:text-teal-900"
          >
            {expanded ? "Hide route timeline" : "Show route timeline & stops"}
            {expanded ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
          </button>
        </div>

        {/* Clean Vertical Route Timeline */}
        {expanded && (
          <div className="mt-4 space-y-5 border-t border-slate-100 pt-4">
            {hasMultiLegTimeline && journey.legs ? (
              <div className="space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                    Route Timeline
                  </h4>
                  <span className="text-xs text-slate-500">
                    {journey.stop_count} stops • {journey.total_distance_km ?? 0} km total
                  </span>
                </div>

                {journey.legs.map((leg, legIdx) => {
                  const palette = LEG_COLORS[legIdx % LEG_COLORS.length];
                  const nextTransfer = transferDetails[legIdx];

                  return (
                    <div key={`leg-${leg.leg_number}-${leg.route_code}`} className="space-y-3">
                      <div className={`rounded-xl border p-4 ${palette.panel}`}>
                        {/* Leg Header */}
                        <div className="flex flex-wrap items-center justify-between gap-2 pb-3 mb-3 border-b border-slate-100">
                          <div className="flex flex-wrap items-center gap-2 text-xs">
                            <span
                              className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 font-bold ${palette.badge}`}
                            >
                              <Bus className="h-3.5 w-3.5" />
                              {formatRouteShort(leg.route_code)}
                            </span>
                            <span className="font-semibold text-navy-900">{leg.route_name}</span>
                          </div>
                          <div className="text-xs font-medium text-slate-600">
                            {leg.leg_distance_km} km • {Math.round(leg.leg_duration_minutes)} min •
                            Est. ₹{Math.round(leg.leg_fare_inr)}
                          </div>
                        </div>

                        {/* Vertical Spine Timeline */}
                        <ol className="relative space-y-0">
                          {leg.stops_timeline.map((item, idx) => {
                            const isBoard = idx === 0;
                            const isAlight = idx === leg.stops_timeline.length - 1;
                            const isLast = idx === leg.stops_timeline.length - 1;

                            return (
                              <li
                                key={`${leg.leg_number}-${item.stop.id}-${idx}`}
                                className="relative flex gap-3.5 pb-3 last:pb-0"
                              >
                                {/* Left Time Column */}
                                <div className="w-[64px] shrink-0 pt-0.5 text-right font-mono text-xs font-semibold text-slate-700">
                                  {item.estimated_time_12h || "—"}
                                </div>

                                {/* Vertical Track + Node */}
                                <div className="relative flex flex-col items-center">
                                  <span
                                    className={`z-10 mt-1 flex h-3.5 w-3.5 items-center justify-center rounded-full ring-4 ${
                                      isBoard
                                        ? palette.dot
                                        : isAlight
                                        ? "bg-navy-900 ring-slate-200"
                                        : "bg-white border-2 border-slate-400 ring-white"
                                    }`}
                                  />
                                  {!isLast && (
                                    <span
                                      className={`w-0.5 flex-1 my-0.5 ${palette.spine} opacity-45`}
                                    />
                                  )}
                                </div>

                                {/* Stop Details */}
                                <div className="flex-1 min-w-0 pb-1">
                                  <div className="flex flex-wrap items-center gap-2">
                                    <span
                                      className={`text-sm ${
                                        isBoard || isAlight
                                          ? "font-bold text-navy-900"
                                          : "font-medium text-slate-800"
                                      }`}
                                    >
                                      {item.stop.name}
                                    </span>
                                    <span className="text-[11px] font-mono text-slate-400">
                                      #{item.sequence}
                                    </span>
                                    {isBoard && (
                                      <span className="rounded-full bg-teal-50 border border-teal-200 px-2 py-0.5 text-[10px] font-semibold text-teal-800">
                                        Boarding
                                      </span>
                                    )}
                                    {isAlight && (
                                      <span className="rounded-full bg-slate-100 border border-slate-300 px-2 py-0.5 text-[10px] font-semibold text-navy-900">
                                        {item.is_transfer_point ? "Transfer Point" : "Destination"}
                                      </span>
                                    )}
                                  </div>
                                  {idx > 0 && (
                                    <div className="mt-0.5 text-[11px] text-slate-500">
                                      {item.distance_from_prev_km.toFixed(2)} km •{" "}
                                      {Math.round(item.duration_from_prev_minutes)} min from
                                      previous stop
                                    </div>
                                  )}
                                </div>
                              </li>
                            );
                          })}
                        </ol>
                      </div>

                      {/* Distinct Transfer Connection Card */}
                      {nextTransfer && (
                        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-200 bg-amber-50/90 px-4 py-3 text-xs text-amber-950">
                          <div className="flex items-center gap-2 font-semibold">
                            <ArrowRightLeft className="h-4 w-4 text-amber-700 shrink-0" />
                            <span>
                              Transfer at <strong>{nextTransfer.transfer_stop.name}</strong>: Change
                              from {formatRouteShort(nextTransfer.from_route)} to{" "}
                              {formatRouteShort(nextTransfer.to_route)}
                            </span>
                          </div>
                          <div className="text-[11px] font-medium text-amber-900">
                            Arrive {nextTransfer.arrival_time_12h || "—"} • Depart{" "}
                            {nextTransfer.next_departure_12h || "—"} (~
                            {nextTransfer.transfer_wait_minutes} min wait)
                          </div>
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            ) : (
              <div>
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                  Route Stops ({journey.ordered_stops.length})
                </h4>
                <ol className="mt-3 space-y-2 border-l-2 border-teal-200 pl-4">
                  {journey.ordered_stops.map((st, idx) => {
                    const isOrigin = idx === 0;
                    const isDest = idx === journey.ordered_stops.length - 1;
                    return (
                      <li key={st.id} className="relative text-sm">
                        <span
                          className={`absolute -left-[22px] top-1.5 h-3 w-3 rounded-full border-2 border-white ${
                            isOrigin ? "bg-teal-700" : isDest ? "bg-navy-900" : "bg-sky-500"
                          }`}
                        />
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-semibold text-navy-900">{st.name}</span>
                          {isOrigin && (
                            <span className="rounded-full bg-teal-50 px-2 py-0.5 text-[10px] font-semibold text-teal-800">
                              Boarding
                            </span>
                          )}
                          {isDest && (
                            <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-navy-900">
                              Destination
                            </span>
                          )}
                        </div>
                      </li>
                    );
                  })}
                </ol>
              </div>
            )}

            {/* Journey Highlights & Stop/Vehicle Facilities */}
            <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
              {cleanReasons.length > 0 && (
                <div className="rounded-xl bg-slate-50 p-3.5 border border-slate-200/80">
                  <div className="flex items-center gap-1.5 text-xs font-bold text-navy-900">
                    <ShieldCheck className="h-4 w-4 text-teal-700" />
                    {t("whyRecommended")}
                  </div>
                  <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-slate-600">
                    {cleanReasons.slice(0, 4).map((r, idx) => (
                      <li key={idx}>{r}</li>
                    ))}
                  </ul>
                </div>
              )}

              <div className="rounded-xl border border-slate-200/80 p-3.5">
                <h5 className="text-xs font-bold text-navy-900 flex items-center gap-1.5">
                  <MapPin className="h-3.5 w-3.5 text-teal-700" />
                  Boarding Stop ({journey.origin_stop.name})
                </h5>
                <div className="mt-2 space-y-1.5">
                  {journey.accessibility.origin_stop_features.map((f) => (
                    <div
                      key={f.feature_name}
                      className="flex items-center justify-between text-xs"
                    >
                      <span className="capitalize text-slate-600">
                        {f.feature_name.replace(/_/g, " ")}
                      </span>
                      <StatusBadge status={f.feature_status} />
                    </div>
                  ))}
                </div>
              </div>

              <div className="rounded-xl border border-slate-200/80 p-3.5">
                <h5 className="text-xs font-bold text-navy-900 flex items-center gap-1.5">
                  <Bus className="h-3.5 w-3.5 text-teal-700" />
                  Bus Accessibility ({displayRoute})
                </h5>
                <div className="mt-2 space-y-1.5">
                  {journey.accessibility.vehicle_features.map((f) => (
                    <div
                      key={f.feature_name}
                      className="flex items-center justify-between text-xs"
                    >
                      <span className="capitalize text-slate-600">
                        {f.feature_name.replace(/_/g, " ")}
                      </span>
                      <StatusBadge status={f.feature_status} />
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </article>
  );
}
