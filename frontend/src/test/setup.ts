import "@testing-library/jest-dom";
import React from "react";
import { vi } from "vitest";

vi.mock("react-leaflet", () => ({
  MapContainer: ({ children }: { children?: React.ReactNode }) =>
    React.createElement("div", { "data-testid": "leaflet-map" }, children),
  TileLayer: () => null,
  Marker: ({ children }: { children?: React.ReactNode }) =>
    React.createElement("div", { "data-testid": "leaflet-marker" }, children),
  CircleMarker: ({ children }: { children?: React.ReactNode }) =>
    React.createElement("div", { "data-testid": "leaflet-shelter-marker" }, children),
  Polyline: () => React.createElement("div", { "data-testid": "leaflet-polyline" }),
  Popup: ({ children }: { children?: React.ReactNode }) =>
    React.createElement("div", null, children),
  useMap: () => ({
    setView: vi.fn(),
    fitBounds: vi.fn(),
  }),
}));
