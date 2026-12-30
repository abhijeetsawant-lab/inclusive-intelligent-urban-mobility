import React, { useEffect, useState } from "react";
import {
  CircleMarker,
  MapContainer,
  Marker,
  Polyline,
  Popup,
  TileLayer,
  useMap,
} from "react-leaflet";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { Maximize2 } from "lucide-react";
import type { BusShelter, JourneyOption, Stop } from "../types/mobility";
import { StatusBadge } from "./StatusBadge";

const CITY_CENTER: [number, number] = [19.8835, 75.3205];
const LEG_LINE_COLORS = ["#0f766e", "#1d4ed8", "#4f46e5"];

function createSequenceIcon(
  label: string,
  variant: "origin" | "destination" | "transfer" | "pilot" | "selected" | "default"
) {
  const colors = {
    origin: "background:#0f766e;color:#ffffff;border:3px solid #ccfbf1;",
    destination: "background:#0f172a;color:#ffffff;border:3px solid #cbd5e1;",
    transfer: "background:#d97706;color:#ffffff;border:3px solid #fef3c7;",
    pilot: "background:#0d9488;color:#ffffff;border:2px solid #ccfbf1;",
    selected: "background:#0284c7;color:#ffffff;border:2px solid #e0f2fe;",
    default: "background:#ffffff;color:#0f172a;border:2px solid #64748b;",
  };
  return L.divIcon({
    className: "custom-stop-marker",
    html: `<div style="width:28px;height:28px;border-radius:9999px;display:flex;align-items:center;justify-content:center;font-weight:700;font-size:11px;box-shadow:0 2px 6px rgba(15,23,42,0.22);${colors[variant]}">${label}</div>`,
    iconSize: [28, 28],
    iconAnchor: [14, 14],
    popupAnchor: [0, -14],
  });
}

function FitMapBounds({
  points,
  fitTrigger,
}: {
  points: [number, number][];
  fitTrigger: number;
}) {
  const map = useMap();
  useEffect(() => {
    if (points.length === 0) return;
    if (points.length === 1) {
      map.setView(points[0], 15);
      return;
    }
    const bounds = L.latLngBounds(points);
    map.fitBounds(bounds, { padding: [44, 44], maxZoom: 15 });
  }, [map, points, fitTrigger]);
  return null;
}

interface CorridorMapProps {
  stops: Stop[];
  shelters?: BusShelter[];
  showShelters?: boolean;
  selectedJourney?: JourneyOption | null;
  originStop?: Stop | null;
  destinationStop?: Stop | null;
  originStopId?: number | null;
  destinationStopId?: number | null;
  heightClass?: string;
}

export function CorridorMap({
  stops,
  shelters = [],
  showShelters = false,
  selectedJourney,
  originStop,
  destinationStop,
  originStopId,
  destinationStopId,
  heightClass = "h-[440px]",
}: CorridorMapProps) {
  const [fitTrigger, setFitTrigger] = useState(0);

  const effOriginId = selectedJourney?.origin_stop.id ?? originStop?.id ?? originStopId ?? null;
  const effDestId =
    selectedJourney?.destination_stop.id ?? destinationStop?.id ?? destinationStopId ?? null;

  const stopById = new Map<number, Stop>();
  for (const s of stops) stopById.set(s.id, s);
  if (originStop) stopById.set(originStop.id, originStop);
  if (destinationStop) stopById.set(destinationStop.id, destinationStop);
  if (selectedJourney) {
    for (const s of selectedJourney.ordered_stops) stopById.set(s.id, s);
  }
  const plottedStops = Array.from(stopById.values());

  const journeyStopIds = new Set(
    selectedJourney ? selectedJourney.ordered_stops.map((s) => s.id) : []
  );
  const transferStopIds = new Set(
    (selectedJourney?.transfer_details || []).map((td) => td.transfer_stop.id)
  );

  // Highlight route path ONLY when supported by a calculated route dataset journey
  const legPolylines: { key: string; color: string; positions: [number, number][] }[] = [];
  if (selectedJourney) {
    if (selectedJourney.legs && selectedJourney.legs.length > 0) {
      selectedJourney.legs.forEach((leg, idx) => {
        const coords: [number, number][] = leg.stops_timeline.map((item) => [
          item.stop.latitude,
          item.stop.longitude,
        ]);
        if (coords.length >= 2) {
          legPolylines.push({
            key: `leg-${leg.leg_number}-${leg.route_code}`,
            color: LEG_LINE_COLORS[idx % LEG_LINE_COLORS.length],
            positions: coords,
          });
        }
      });
    } else if (selectedJourney.ordered_stops.length >= 2) {
      legPolylines.push({
        key: "single-leg",
        color: LEG_LINE_COLORS[0],
        positions: selectedJourney.ordered_stops.map((s) => [s.latitude, s.longitude]),
      });
    }
  }

  const allJourneyCoords: [number, number][] = selectedJourney
    ? selectedJourney.ordered_stops.map((s) => [s.latitude, s.longitude])
    : [];

  const fitPoints: [number, number][] =
    allJourneyCoords.length >= 2
      ? allJourneyCoords
      : originStop && destinationStop
      ? [
          [originStop.latitude, originStop.longitude],
          [destinationStop.latitude, destinationStop.longitude],
        ]
      : plottedStops.length > 0
      ? plottedStops.slice(0, 60).map((s) => [s.latitude, s.longitude])
      : [];

  return (
    <div className="rounded-2xl border border-slate-200 bg-white overflow-hidden shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 bg-white px-4 py-2.5 text-xs text-slate-600">
        <div className="flex flex-wrap items-center gap-3 font-medium">
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-teal-700 inline-block" /> Origin
          </span>
          {transferStopIds.size > 0 && (
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-amber-600 inline-block" /> Transfer
            </span>
          )}
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-navy-900 inline-block" /> Destination
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-sky-500 inline-block" /> Bus Stop
          </span>
          {showShelters && (
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-amber-500 inline-block" /> Shelter
            </span>
          )}
        </div>

        <button
          type="button"
          onClick={() => setFitTrigger((c) => c + 1)}
          aria-label="Fit map to route"
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-semibold text-navy-900 hover:bg-slate-100 transition-colors"
        >
          <Maximize2 className="h-3.5 w-3.5 text-teal-700" aria-hidden="true" />
          {legPolylines.length > 0 ? "Fit to Route" : "Reset View"}
        </button>
      </div>

      <div className={`w-full ${heightClass}`}>
        <MapContainer
          center={fitPoints.length > 0 ? fitPoints[0] : CITY_CENTER}
          zoom={14}
          className="h-full w-full"
          scrollWheelZoom={true}
        >
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />

          <FitMapBounds points={fitPoints} fitTrigger={fitTrigger} />

          {/* Route stop-to-stop connection lines when a connected route is selected */}
          {legPolylines.map((poly) => (
            <Polyline
              key={poly.key}
              positions={poly.positions}
              pathOptions={{
                color: poly.color,
                weight: 5,
                dashArray: "8 6",
                opacity: 0.9,
              }}
            />
          ))}

          {/* Optional Bus Shelter Layer */}
          {showShelters &&
            shelters.map((sh) => (
              <CircleMarker
                key={`sh-${sh.id}`}
                center={[sh.latitude, sh.longitude]}
                radius={5.5}
                pathOptions={{
                  color: "#b45309",
                  fillColor: "#f59e0b",
                  fillOpacity: 0.85,
                  weight: 1.5,
                }}
              >
                <Popup>
                  <div className="min-w-[210px] space-y-1 text-xs text-slate-800">
                    <div className="font-bold text-navy-900">Bus Shelter: {sh.name}</div>
                    <div className="font-mono text-[11px] text-slate-500">
                      {sh.latitude.toFixed(5)}, {sh.longitude.toFixed(5)}
                    </div>
                    {sh.matched_stop_name && (
                      <div className="rounded bg-slate-50 p-1.5 border border-slate-200 text-[11px]">
                        Nearest stop: <strong>{sh.matched_stop_name}</strong> ({sh.distance_meters} m)
                      </div>
                    )}
                    <div className="text-[10px] text-slate-500">
                      Wheelchair &amp; ramp accessibility: Not verified
                    </div>
                  </div>
                </Popup>
              </CircleMarker>
            ))}

          {/* Bus Stop Markers */}
          {plottedStops.map((stop, idx) => {
            const isTransfer = transferStopIds.has(stop.id);
            const seqValues = Object.values(stop.sequence_numbers || {});
            const seqLabel =
              stop.id === effOriginId
                ? "A"
                : stop.id === effDestId
                ? "B"
                : isTransfer
                ? "T"
                : seqValues.length > 0
                ? String(seqValues[0])
                : stop.pilot_sequence
                ? String(stop.pilot_sequence)
                : String(idx + 1);

            let variant: "origin" | "destination" | "transfer" | "pilot" | "selected" | "default" =
              "default";
            if (stop.id === effOriginId) variant = "origin";
            else if (stop.id === effDestId) variant = "destination";
            else if (isTransfer) variant = "transfer";
            else if (journeyStopIds.has(stop.id)) variant = "selected";
            else if (stop.is_pilot_candidate) variant = "pilot";

            return (
              <Marker
                key={stop.id}
                position={[stop.latitude, stop.longitude]}
                icon={createSequenceIcon(seqLabel, variant)}
              >
                <Popup>
                  <div className="min-w-[215px] space-y-1.5 text-xs text-slate-800">
                    <div className="font-bold text-sm text-navy-900">{stop.name}</div>
                    <div className="font-mono text-[11px] text-slate-500">
                      Stop #{stop.external_stop_id} • {stop.latitude.toFixed(5)},{" "}
                      {stop.longitude.toFixed(5)}
                    </div>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <StatusBadge status={stop.verification_status} label="GIS Verified" />
                      {isTransfer && <StatusBadge status="ESTIMATED" label="Transfer Point" />}
                    </div>
                    {stop.matched_shelters && stop.matched_shelters.length > 0 ? (
                      <div className="rounded bg-emerald-50 border border-emerald-200 p-1.5 text-[11px] text-emerald-900">
                        Bus shelter nearby: <strong>{stop.matched_shelters[0].shelter_name}</strong>{" "}
                        ({stop.matched_shelters[0].distance_meters} m)
                      </div>
                    ) : (
                      <div className="text-[11px] text-slate-500">
                        Shelter status: Unknown
                      </div>
                    )}
                    <div className="text-[10px] text-slate-500">
                      Wheelchair access: Not verified
                    </div>
                  </div>
                </Popup>
              </Marker>
            );
          })}
        </MapContainer>
      </div>
    </div>
  );
}
