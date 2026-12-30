import React from "react";

interface StatusBadgeProps {
  status: string;
  label?: string;
}

const STYLE_MAP: Record<string, string> = {
  VERIFIED: "bg-emerald-50 text-emerald-800 border-emerald-200",
  VERIFIED_OPERATIONAL: "bg-emerald-50 text-emerald-800 border-emerald-200",
  VERIFIED_AVAILABLE: "bg-emerald-50 text-emerald-800 border-emerald-200",
  VERIFIED_COMPATIBLE: "bg-emerald-50 text-emerald-800 border-emerald-200",
  AVAILABLE: "bg-emerald-50 text-emerald-800 border-emerald-200",
  ACTIVE: "bg-emerald-50 text-emerald-800 border-emerald-200",
  SOURCE_REPORTED: "bg-sky-50 text-sky-800 border-sky-200",
  CONFIGURED: "bg-sky-50 text-sky-800 border-sky-200",
  DEMO_SIMULATED: "bg-teal-50 text-teal-800 border-teal-200",
  GIS_PILOT_DEMONSTRATION: "bg-slate-100 text-slate-700 border-slate-200",
  ESTIMATED: "bg-amber-50 text-amber-800 border-amber-200",
  PARTIAL_CONCERN: "bg-amber-50 text-amber-800 border-amber-200",
  UNCONFIRMED: "bg-amber-50 text-amber-900 border-amber-300",
  VERIFIED_UNAVAILABLE: "bg-rose-50 text-rose-800 border-rose-200",
  INCOMPATIBLE: "bg-rose-50 text-rose-800 border-rose-200",
  UNVERIFIED: "bg-amber-50 text-amber-900 border-amber-300",
  UNKNOWN: "bg-slate-100 text-slate-700 border-slate-300",
  UNAVAILABLE: "bg-slate-100 text-slate-700 border-slate-300",
};

const DEFAULT_LABELS: Record<string, string> = {
  DEMO_SIMULATED: "Mobility Network",
  GIS_PILOT_DEMONSTRATION: "GIS Network",
  VERIFIED_COMPATIBLE: "Accessible Match",
};

export function StatusBadge({ status, label }: StatusBadgeProps) {
  const normalized = status.toUpperCase();
  const styles = STYLE_MAP[normalized] || "bg-slate-100 text-slate-700 border-slate-300";
  const display = label || DEFAULT_LABELS[normalized] || normalized.replace(/_/g, " ");

  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-semibold tracking-wide ${styles}`}
    >
      {display}
    </span>
  );
}
