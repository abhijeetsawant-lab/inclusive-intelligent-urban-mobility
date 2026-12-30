import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Database,
  FileWarning,
  History,
  Info,
  ShieldCheck,
} from "lucide-react";
import { StatusBadge } from "../components/StatusBadge";
import { useLanguage } from "../hooks/useLanguage";
import { mobilityApi } from "../services/api";
import type { DataStatus, DemoNetworkSummary } from "../types/mobility";

export function DataSourcesPage() {
  const { t } = useLanguage();
  const [status, setStatus] = useState<DataStatus | null>(null);
  const [network, setNetwork] = useState<DemoNetworkSummary | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      mobilityApi.getDataStatus(),
      mobilityApi.getDemoNetwork().catch(() => null),
    ])
      .then(([st, net]) => {
        setStatus(st);
        setNetwork(net);
      })
      .catch(() => setError("Failed to load data provenance information."));
  }, []);

  return (
    <div className="space-y-6">
      {/* Header */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Database className="h-6 w-6 text-teal-700" aria-hidden="true" />
            <h1 className="text-2xl font-bold text-navy-900">{t("dataTitle")}</h1>
          </div>
          <StatusBadge status="VERIFIED" label="GIS Coordinates Verified" />
        </div>
        <p className="text-sm text-slate-600">{t("dataSubtitle")}</p>

        {/* Data Verification Legend */}
        <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-slate-100 text-xs">
          <span className="font-semibold text-navy-900">Verification States:</span>
          <StatusBadge status="VERIFIED" />
          <StatusBadge status="SOURCE_REPORTED" />
          <StatusBadge status="CONFIGURED" />
          <StatusBadge status="ESTIMATED" />
          <StatusBadge status="UNVERIFIED" />
          <StatusBadge status="UNKNOWN" />
        </div>
      </section>

      {/* Transparent Mobility Network Data Disclosure (Dedicated Data Sources Transparency) */}
      <section className="rounded-2xl border border-sky-200 bg-sky-50/70 p-5 space-y-2.5 text-sm text-slate-800">
        <div className="flex items-center gap-2 font-bold text-navy-900">
          <Info className="h-5 w-5 text-sky-700 shrink-0" />
          Dataset Transparency: Verified GIS vs. Configured Mobility Network Data
        </div>
        <p className="text-xs leading-relaxed text-slate-700">
          This platform combines <strong>verified geographic bus stop and shelter coordinates</strong>{" "}
          from Chhatrapati Sambhajinagar GIS datasets with{" "}
          <strong>configured mobility network data</strong> (
          {network ? `${network.route_count} routes across ${network.connected_stops_count} stops` : "multi-route corridors"}
          , scheduled bus timings, service frequencies, estimated travel durations, and distance-based
          estimated fare slabs).
        </p>
        <p className="text-xs leading-relaxed text-slate-700">
          <strong>Important notice:</strong> While bus stop coordinates and shelter locations are
          sourced directly from the imported GIS files, the configured bus routes, bus timings,
          stop-to-stop durations, and estimated fare values in the current mobility dataset are{" "}
          <strong>not independently verified official public transport operational schedules or tariffs</strong>
          , and scheduled departures do not represent live GPS bus tracking. Wheelchair and vehicle
          accessibility attributes remain marked <code>UNKNOWN</code> until verified through field
          audits.
        </p>
      </section>

      {error && (
        <div
          role="alert"
          className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900"
        >
          {error}
        </div>
      )}

      {status && (
        <>
          {/* Database Metrics */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
              <div className="text-xs font-medium text-slate-500">Imported GIS Bus Stops</div>
              <div className="mt-1 text-2xl font-bold text-navy-900">
                {status.total_stops_count}
              </div>
              <div className="mt-0.5 text-[11px] text-emerald-700 font-semibold">
                {status.verified_stops_count} coordinates verified
              </div>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
              <div className="text-xs font-medium text-slate-500">Imported GIS Shelters</div>
              <div className="mt-1 text-2xl font-bold text-navy-900">
                {status.total_shelters_count ?? 0}
              </div>
              <div className="mt-0.5 text-[11px] text-sky-700 font-semibold">
                {status.matched_shelters_count ?? 0} matched to{" "}
                {status.stops_with_shelter_match_count ?? 0} stops (≤ 100 m)
              </div>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
              <div className="text-xs font-medium text-slate-500">Configured Network Routes</div>
              <div className="mt-1 text-2xl font-bold text-navy-900">
                {network ? network.route_count : 0}
              </div>
              <div className="mt-0.5 text-[11px] text-amber-800 font-semibold">
                {status.verified_routes_count} officially verified routes
              </div>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
              <div className="text-xs font-medium text-slate-500">Last GIS Import</div>
              <div className="mt-1 text-sm font-bold text-navy-900">
                {status.last_import_at
                  ? status.last_import_at.slice(0, 19).replace("T", " ") + " UTC"
                  : "Not run"}
              </div>
              <div className="mt-0.5 text-[11px] text-slate-500">
                Sources registered: {status.sources.length}
              </div>
            </div>
          </div>

          {/* Raw GIS Files */}
          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-base font-bold text-navy-900">Raw GIS Source Files (Unmodified)</h2>
            <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
              {Object.entries(status.raw_files_present).map(([fname, present]) => (
                <div
                  key={fname}
                  className="flex items-center justify-between rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm"
                >
                  <code className="font-semibold text-navy-900">backend/data/raw/{fname}</code>
                  {present ? (
                    <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-700">
                      <CheckCircle2 className="h-4 w-4" /> Present &amp; Imported
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 text-xs font-semibold text-amber-800">
                      <FileWarning className="h-4 w-4" /> Missing
                    </span>
                  )}
                </div>
              ))}
            </div>
          </section>

          {/* Import Run Audit Table */}
          {status.import_runs && status.import_runs.length > 0 && (
            <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <h2 className="text-base font-bold text-navy-900 flex items-center gap-2">
                <History className="h-5 w-5 text-teal-700" />
                GIS Import Audit Log
              </h2>
              <div className="mt-3 overflow-x-auto">
                <table className="w-full text-left text-xs sm:text-sm">
                  <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                    <tr>
                      <th className="py-2 pr-3">Dataset</th>
                      <th className="py-2 pr-3">Total</th>
                      <th className="py-2 pr-3">Inserted</th>
                      <th className="py-2 pr-3">Rejected</th>
                      <th className="py-2 pr-3">Matched</th>
                      <th className="py-2">Notes</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {status.import_runs.slice(0, 6).map((run) => (
                      <tr key={run.id}>
                        <td className="py-2.5 pr-3 font-semibold text-navy-900">
                          {run.dataset_name}
                        </td>
                        <td className="py-2.5 pr-3">{run.total_features}</td>
                        <td className="py-2.5 pr-3 text-emerald-700 font-semibold">
                          {run.imported_count}
                        </td>
                        <td className="py-2.5 pr-3 text-rose-700 font-semibold">
                          {run.rejected_count}
                        </td>
                        <td className="py-2.5 pr-3">{run.matched_count}</td>
                        <td className="py-2.5 text-xs text-slate-600">{run.notes}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}

          {/* Warnings & Missing Official Verification */}
          {(status.data_quality_warnings.length > 0 || status.missing_information.length > 0) && (
            <section className="rounded-2xl border border-amber-200 bg-amber-50 p-5 space-y-3">
              <h2 className="text-base font-bold text-amber-950 flex items-center gap-2">
                <AlertTriangle className="h-5 w-5 text-amber-700" />
                Data Quality Notes &amp; Pending Official Verification
              </h2>
              {status.data_quality_warnings.length > 0 && (
                <ul className="list-disc pl-5 text-xs sm:text-sm text-amber-950 space-y-1">
                  {status.data_quality_warnings.map((w, i) => (
                    <li key={i}>{w}</li>
                  ))}
                </ul>
              )}
              {status.missing_information.length > 0 && (
                <div>
                  <div className="text-xs font-bold uppercase tracking-wider text-amber-900 mb-1">
                    Information Awaiting Independent Official Verification
                  </div>
                  <ul className="list-disc pl-5 text-xs sm:text-sm text-amber-950 space-y-1">
                    {status.missing_information.map((m, i) => (
                      <li key={i}>{m}</li>
                    ))}
                  </ul>
                </div>
              )}
            </section>
          )}

          {/* Provenance Table */}
          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-base font-bold text-navy-900 flex items-center gap-2">
              <ShieldCheck className="h-5 w-5 text-teal-700" />
              Registered Data Sources &amp; Provenance
            </h2>
            <div className="mt-3 overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                  <tr>
                    <th className="py-2 pr-4">Source</th>
                    <th className="py-2 pr-4">Type</th>
                    <th className="py-2 pr-4">Collected</th>
                    <th className="py-2">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {status.sources.map((src) => (
                    <tr key={src.id}>
                      <td className="py-3 pr-4 font-semibold text-navy-900">
                        {src.name}
                        {src.notes && (
                          <div className="text-xs font-normal text-slate-500 mt-0.5">
                            {src.notes}
                          </div>
                        )}
                      </td>
                      <td className="py-3 pr-4 text-slate-700">{src.source_type}</td>
                      <td className="py-3 pr-4 text-slate-600">{src.collected_at || "—"}</td>
                      <td className="py-3">
                        <StatusBadge status={src.verification_status} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
