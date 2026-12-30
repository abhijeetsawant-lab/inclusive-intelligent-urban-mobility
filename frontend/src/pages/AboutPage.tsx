import React from "react";
import { Link } from "react-router-dom";
import {
  Accessibility,
  Cpu,
  Database,
  MapPin,
  ShieldCheck,
  Sparkles,
  Users,
  Volume2,
} from "lucide-react";

export function AboutPage() {
  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8 space-y-3">
        <span className="inline-flex rounded-full bg-teal-50 px-3 py-1 text-xs font-semibold text-teal-800 border border-teal-200">
          Chhatrapati Sambhajinagar, Maharashtra • Smart Urban Transit Platform
        </span>
        <h1 className="text-2xl font-bold text-navy-900 sm:text-3xl">
          About Inclusive &amp; Intelligent Urban Mobility
        </h1>
        <p className="text-sm leading-relaxed text-slate-600 max-w-3xl sm:text-base">
          Public transportation should be clear, accessible, and effortless for every commuter —
          students, daily riders, senior citizens, people with limited mobility, wheelchair users,
          and visitors. This platform brings together city GIS stop and shelter data, multi-route
          Dijkstra journey optimization, transparent accessibility profiles, and multilingual Gemini
          AI voice assistance.
        </p>
      </section>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-2">
          <ShieldCheck className="h-6 w-6 text-teal-700" />
          <h2 className="text-base font-bold text-navy-900">Transparent Data Provenance</h2>
          <p className="text-xs leading-relaxed text-slate-600">
            Every stop coordinate, shelter match, route sequence, bus timing, fare estimate, and
            accessibility status is backed by structured SQLite records with clear verification
            tracking on the Data Sources page.
          </p>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-2">
          <Sparkles className="h-6 w-6 text-teal-700" />
          <h2 className="text-base font-bold text-navy-900">Multilingual Gemini AI &amp; Voice</h2>
          <p className="text-xs leading-relaxed text-slate-600">
            Powered by Google Gemini with live backend function calling, the assistant understands
            English, Hindi, and Marathi queries, retrieves real database journeys, and supports both
            voice input and read-aloud audio playback.
          </p>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-2">
          <Accessibility className="h-6 w-6 text-teal-700" />
          <h2 className="text-base font-bold text-navy-900">Inclusive Accessibility Engine</h2>
          <p className="text-xs leading-relaxed text-slate-600">
            Commuter profiles tailor route scoring around walking distance, transfers, and boarding
            shelters while strictly separating stop shelters from unverified wheelchair and vehicle
            ramp access.
          </p>
        </div>
      </div>

      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
        <h2 className="text-lg font-bold text-navy-900 flex items-center gap-2">
          <Cpu className="h-5 w-5 text-teal-700" />
          Platform Technology Overview
        </h2>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4 text-xs">
          <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-1.5">
            <div className="font-bold text-navy-900 flex items-center gap-1.5">
              <Database className="h-4 w-4 text-teal-700" /> Backend &amp; GIS Database
            </div>
            <p className="text-slate-600 leading-relaxed">
              Python, FastAPI, SQLAlchemy, SQLite, Pydantic v2, and an idempotent GIS stop &amp;
              shelter ingestion and Haversine matching pipeline.
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-1.5">
            <div className="font-bold text-navy-900 flex items-center gap-1.5">
              <MapPin className="h-4 w-4 text-teal-700" /> Routing &amp; Mapping
            </div>
            <p className="text-slate-600 leading-relaxed">
              Multi-objective Dijkstra shortest-path engine supporting direct, reverse, and transfer
              journeys with interactive Leaflet &amp; OpenStreetMap visualization.
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-1.5">
            <div className="font-bold text-navy-900 flex items-center gap-1.5">
              <Volume2 className="h-4 w-4 text-teal-700" /> AI &amp; Two-Way Voice
            </div>
            <p className="text-slate-600 leading-relaxed">
              Server-side Google Gen AI SDK with 11 live transit functions, session context, and
              browser Web Speech API voice input and read-aloud output.
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-1.5">
            <div className="font-bold text-navy-900 flex items-center gap-1.5">
              <Users className="h-4 w-4 text-teal-700" /> Accessible Web Interface
            </div>
            <p className="text-slate-600 leading-relaxed">
              React 18, TypeScript, Vite, Tailwind CSS, keyboard-accessible navigation, responsive
              layouts, and English / हिन्दी / मराठी language switching.
            </p>
          </div>
        </div>
      </section>

      <div className="flex flex-wrap gap-3">
        <Link
          to="/planner"
          className="rounded-xl bg-teal-700 px-5 py-2.5 text-sm font-bold text-white hover:bg-teal-800 transition-colors"
        >
          Open Journey Planner
        </Link>
        <Link
          to="/data-sources"
          className="rounded-xl border border-slate-300 bg-white px-5 py-2.5 text-sm font-bold text-navy-900 hover:bg-slate-50 transition-colors"
        >
          Review Data Sources &amp; Transparency
        </Link>
      </div>
    </div>
  );
}
