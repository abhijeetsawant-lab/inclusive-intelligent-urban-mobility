import type {
  AccessibilityOverview,
  AccessibilityPreferences,
  AIChatResponse,
  AIHealthResponse,
  BackendHealth,
  BusShelter,
  ChatMessage,
  DataStatus,
  DemoNetworkSummary,
  DemoNextBus,
  JourneySearchResponse,
  LanguageCode,
  PilotCorridor,
  RouteSummary,
  Stop,
  StopAccessibilityDetail,
} from "../types/mobility";

const API_BASE =
  (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, "") ||
  "http://127.0.0.1:8000";

export class ApiError extends Error {
  status: number;
  code?: string;

  constructor(message: string, status: number, code?: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      headers: {
        "Content-Type": "application/json",
        ...(init?.headers || {}),
      },
      ...init,
    });
  } catch {
    throw new ApiError(
      "The mobility service is currently unreachable. Please make sure the backend server is running and try again.",
      0,
      "BACKEND_UNAVAILABLE"
    );
  }

  const text = await response.text();
  let data: unknown = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = text;
  }

  if (!response.ok) {
    const detail = (data as { detail?: unknown })?.detail;
    if (detail && typeof detail === "object" && "message" in detail) {
      const typed = detail as { message: string; code?: string };
      throw new ApiError(typed.message, response.status, typed.code);
    }
    if (typeof detail === "string") {
      throw new ApiError(detail, response.status);
    }
    throw new ApiError(
      "We could not complete your request right now. Please try again in a moment.",
      response.status
    );
  }

  return data as T;
}

export const mobilityApi = {
  getHealth: () => requestJson<BackendHealth>("/api/health"),
  getStops: (opts?: { pilotOnly?: boolean; demoOnly?: boolean; limit?: number }) => {
    const params = new URLSearchParams();
    if (opts?.pilotOnly) params.set("pilot_only", "true");
    if (opts?.demoOnly) params.set("demo_only", "true");
    if (opts?.limit) params.set("limit", String(opts.limit));
    const qs = params.toString();
    return requestJson<Stop[]>(`/api/stops${qs ? `?${qs}` : ""}`);
  },
  searchStops: (q: string, limit = 15) => {
    const params = new URLSearchParams({ q, limit: String(limit) });
    return requestJson<Stop[]>(`/api/stops/search?${params.toString()}`);
  },
  getShelters: () => requestJson<BusShelter[]>("/api/shelters"),
  getPilotCorridors: () => requestJson<PilotCorridor[]>("/api/pilot-corridors"),
  getDemoNetwork: () => requestJson<DemoNetworkSummary>("/api/demo/network"),
  getDemoNextBus: (routeCode?: string) => {
    const qs = routeCode ? `?route_code=${encodeURIComponent(routeCode)}` : "";
    return requestJson<DemoNextBus>(`/api/demo/next-bus${qs}`);
  },
  getRoutes: () => requestJson<RouteSummary[]>("/api/routes"),
  getAccessibilityOverview: () => requestJson<AccessibilityOverview>("/api/accessibility"),
  getStopAccessibility: (stopId: number) =>
    requestJson<StopAccessibilityDetail>(`/api/stops/${stopId}/accessibility`),
  getDataStatus: () => requestJson<DataStatus>("/api/data/status"),
  getAIHealth: (live = false) =>
    requestJson<AIHealthResponse>(`/api/ai/health${live ? "?live=true" : ""}`),
  searchJourneys: (payload: {
    origin_stop_id: number;
    destination_stop_id: number;
    departure_time?: string | null;
    preferences: AccessibilityPreferences;
  }) =>
    requestJson<JourneySearchResponse>("/api/journeys/search", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  chatWithAI: (payload: {
    message: string;
    session_id?: string | null;
    language: LanguageCode;
    history: ChatMessage[];
  }) =>
    requestJson<AIChatResponse>("/api/ai/chat", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
