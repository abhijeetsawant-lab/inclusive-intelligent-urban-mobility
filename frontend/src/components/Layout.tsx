import React, { useEffect, useState } from "react";
import { NavLink } from "react-router-dom";
import {
  Accessibility,
  Bus,
  Database,
  Globe,
  Home,
  Info,
  Map as MapIcon,
  MessageSquareText,
  Navigation,
} from "lucide-react";
import { useLanguage } from "../hooks/useLanguage";
import { mobilityApi } from "../services/api";
import type { BackendHealth, LanguageCode } from "../types/mobility";

export function Layout({ children }: { children: React.ReactNode }) {
  const { language, setLanguage, t } = useLanguage();
  const [health, setHealth] = useState<BackendHealth | null>(null);
  const [offline, setOffline] = useState(false);

  useEffect(() => {
    let active = true;
    mobilityApi
      .getHealth()
      .then((res) => {
        if (active) {
          setHealth(res);
          setOffline(false);
        }
      })
      .catch(() => {
        if (active) {
          setOffline(true);
        }
      });
    return () => {
      active = false;
    };
  }, []);

  const navItems = [
    { to: "/", label: t("navHome"), icon: Home },
    { to: "/planner", label: t("navPlanner"), icon: Navigation },
    { to: "/assistant", label: t("navAssistant"), icon: MessageSquareText },
    { to: "/map", label: t("navMap"), icon: MapIcon },
    { to: "/accessibility", label: t("navAccessibility"), icon: Accessibility },
    { to: "/data-sources", label: t("navData"), icon: Database },
    { to: "/about", label: t("navAbout"), icon: Info },
  ];

  return (
    <div className="min-h-screen flex flex-col bg-slate-50/80 text-slate-900">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:rounded-md focus:bg-teal-700 focus:px-4 focus:py-2 focus:text-white"
      >
        Skip to main content
      </a>

      <header className="sticky top-0 z-30 border-b border-slate-200/90 bg-white/95 backdrop-blur-md">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="flex flex-wrap items-center justify-between gap-3 py-3">
            <NavLink to="/" className="flex items-center gap-3 group focus:outline-none">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-teal-700 text-white shadow-sm group-hover:bg-teal-800 transition-colors">
                <Bus className="h-5 w-5" aria-hidden="true" />
              </div>
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-sm font-bold tracking-tight text-navy-900 sm:text-base">
                    {t("brandName")}
                  </span>
                  <span className="hidden rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-600 md:inline-block">
                    {t("cityBadge")}
                  </span>
                </div>
                <p className="text-xs text-slate-500">{t("tagline")}</p>
              </div>
            </NavLink>

            <div className="flex items-center gap-2.5">
              <div
                className="flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 p-1"
                role="group"
                aria-label="Language selection"
              >
                <Globe className="h-3.5 w-3.5 text-slate-400 ml-1" aria-hidden="true" />
                {(
                  [
                    { code: "en", label: "EN" },
                    { code: "hi", label: "हिन्दी" },
                    { code: "mr", label: "मराठी" },
                  ] as { code: LanguageCode; label: string }[]
                ).map((item) => (
                  <button
                    key={item.code}
                    type="button"
                    onClick={() => setLanguage(item.code)}
                    aria-pressed={language === item.code}
                    className={`rounded-md px-2.5 py-1 text-xs font-semibold transition-colors ${
                      language === item.code
                        ? "bg-teal-700 text-white shadow-xs"
                        : "text-slate-600 hover:bg-slate-200/70 hover:text-navy-900"
                    }`}
                  >
                    {item.label}
                  </button>
                ))}
              </div>

              <div
                className={`hidden md:flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium border ${
                  offline
                    ? "bg-rose-50 text-rose-700 border-rose-200"
                    : "bg-emerald-50 text-emerald-800 border-emerald-200"
                }`}
              >
                <span
                  className={`h-2 w-2 rounded-full ${offline ? "bg-rose-600" : "bg-emerald-600"}`}
                />
                {offline ? "Service Offline" : health ? "Mobility Network" : "Connecting..."}
              </div>
            </div>
          </div>

          <nav
            aria-label="Primary navigation"
            className="flex gap-1 overflow-x-auto pb-2 -mx-1 px-1"
          >
            {navItems.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                end={to === "/"}
                className={({ isActive }) =>
                  `inline-flex items-center gap-1.5 whitespace-nowrap rounded-lg px-3.5 py-2 text-sm font-medium transition-colors min-h-[40px] ${
                    isActive
                      ? "bg-teal-50 text-teal-900 font-semibold ring-1 ring-inset ring-teal-200"
                      : "text-slate-600 hover:bg-slate-100 hover:text-navy-900"
                  }`
                }
              >
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{label}</span>
              </NavLink>
            ))}
          </nav>
        </div>
      </header>

      <main
        id="main-content"
        className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 lg:px-8"
      >
        {children}
      </main>

      <footer className="border-t border-slate-200 bg-white py-5 text-xs text-slate-500">
        <div className="mx-auto flex max-w-7xl flex-col gap-2 px-4 sm:flex-row sm:items-center sm:justify-between sm:px-6 lg:px-8">
          <p>
            <strong className="text-slate-700">Inclusive Urban Mobility AI</strong> — Chhatrapati
            Sambhajinagar, Maharashtra. Built for accessible, transparent public transit planning.
          </p>
          <p>
            Map tiles &copy;{" "}
            <a
              href="https://www.openstreetmap.org/copyright"
              target="_blank"
              rel="noreferrer"
              className="underline hover:text-teal-700"
            >
              OpenStreetMap contributors
            </a>
          </p>
        </div>
      </footer>
    </div>
  );
}
