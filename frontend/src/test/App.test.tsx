import React from "react";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { detectSpeechLocale, sanitizeTextForSpeech } from "../hooks/useSpeechSynthesis";
import { cleanCommuterCopy, formatRouteLabel, formatTagLabel } from "../utils/formatters";

function mockFetchHandlers(handlers: Record<string, unknown>) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      for (const [pattern, payload] of Object.entries(handlers)) {
        if (url.includes(pattern)) {
          return {
            ok: true,
            status: 200,
            text: async () => JSON.stringify(payload),
          } as Response;
        }
      }
      return {
        ok: false,
        status: 404,
        text: async () => JSON.stringify({ detail: "Not found" }),
      } as Response;
    })
  );
}

const PILOT_STOPS = [
  {
    id: 1,
    external_stop_id: "3624",
    name: "MILL CORNER",
    alternate_names: ["Mill Corner"],
    latitude: 19.883673,
    longitude: 75.316536,
    verification_status: "VERIFIED",
    confidence: "HIGH",
    sequence_numbers: {},
    is_pilot_candidate: true,
    pilot_sequence: 1,
    matched_shelters: [
      {
        shelter_id: 1,
        external_shelter_id: "SH_FID_78",
        shelter_name: "Mill Corner towards Barapulla",
        distance_meters: 19.8,
        matching_threshold_meters: 100,
        matching_method: "HAVERSINE_NEAREST_STOP",
        shelter_present: "y",
        foundation_present: "y",
        verification_status: "SOURCE_REPORTED",
      },
    ],
  },
  {
    id: 2,
    external_stop_id: "2991",
    name: "UNIVERSITY GATE",
    alternate_names: ["University Gate"],
    latitude: 19.892412,
    longitude: 75.314529,
    verification_status: "VERIFIED",
    confidence: "HIGH",
    sequence_numbers: {},
    is_pilot_candidate: true,
    pilot_sequence: 6,
    matched_shelters: [],
  },
  {
    id: 3,
    external_stop_id: "2938",
    name: "CIDCO BUS STAND",
    alternate_names: ["CIDCO"],
    latitude: 19.8744,
    longitude: 75.3676,
    verification_status: "VERIFIED",
    confidence: "HIGH",
    sequence_numbers: {},
    is_pilot_candidate: false,
    pilot_sequence: null,
    matched_shelters: [],
  },
];

describe("Inclusive Urban Mobility AI Frontend", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    window.history.pushState({}, "", "/");
    window.localStorage.clear();
  });

  it("renders professional Home Dashboard with Mobility Network metrics, zero demo badges, and EN/HI/MR switching", async () => {
    mockFetchHandlers({
      "/api/health": {
        status: "ok",
        service: "Inclusive Urban Mobility AI",
        version: "1.0.0",
        city: "Chhatrapati Sambhajinagar",
        operational_mode: "GIS_PILOT_DEMONSTRATION",
        database_connected: true,
        stops_loaded: 993,
        shelters_loaded: 97,
        routes_loaded: 0,
        gemini_configured: true,
        gemini_model: "gemini-3.5-flash-lite",
      },
      "/api/data/status": {
        city: "Chhatrapati Sambhajinagar",
        state: "Maharashtra, India",
        database_initialized: true,
        operational_mode: "GIS_PILOT_DEMONSTRATION",
        verified_stops_count: 993,
        total_stops_count: 993,
        total_shelters_count: 97,
        matched_shelters_count: 91,
        stops_with_shelter_match_count: 84,
        verified_routes_count: 0,
        total_routes_count: 0,
        corridors: [],
        sources: [],
        data_quality_warnings: [],
        missing_information: [],
        raw_files_present: { "bus_stops.geojson": true, "bus_shelters.geojson": true },
      },
      "/api/pilot-corridors": [],
      "/api/shelters": [],
      "/api/demo/network": {
        network_name: "Mobility Network",
        source_label: "DEMO_SIMULATED",
        badge_text: "DEMO MODE — SIMULATED BUS SCHEDULE",
        disclaimer: "Configured mobility dataset.",
        route_count: 10,
        connected_stops_count: 25,
        supported_od_combinations: 600,
        fare_slabs: [{ min_km: 0, max_km: 3, fare_inr: 10, label: "Up to 3 km" }],
        routes: [],
      },
      "/api/demo/next-bus": {
        route_id: "DEMO-17",
        route_name: "Mill Corner → University Gate",
        source_label: "DEMO_SIMULATED",
        badge_text: "DEMO MODE — SIMULATED BUS SCHEDULE",
        is_simulated: true,
        current_time_ist: "14:05",
        current_time_12h: "02:05 PM IST",
        next_departure_24h: "14:20",
        next_departure_12h: "02:20 PM",
        next_departure_display: "02:20 PM (in 15 min)",
        following_departure_12h: "02:40 PM",
        estimated_arrival_12h: "02:38 PM",
        minutes_remaining: 15,
        frequency_minutes: 20,
        first_departure_12h: "07:00 AM",
        last_departure_12h: "09:00 PM",
        operating_days: "Monday–Sunday",
        disclaimer: "Scheduled timings.",
      },
      "/api/stops": PILOT_STOPS,
    });

    const user = userEvent.setup();
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText("993")).toBeInTheDocument();
      expect(screen.getByText("97")).toBeInTheDocument();
      expect(screen.getByText("10 Routes")).toBeInTheDocument();
      expect(screen.getByText("600")).toBeInTheDocument();
      // Confirm no demo-mode banners appear in commuter UI
      expect(screen.queryByText(/DEMO MODE/i)).not.toBeInTheDocument();
      expect(screen.queryByText(/SIMULATED BUS SCHEDULE/i)).not.toBeInTheDocument();
    });

    // Switch language to Marathi & Hindi without Gemini
    await user.click(screen.getByRole("button", { name: "मराठी" }));
    expect(screen.getByRole("link", { name: /प्रवास नियोजक/i })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "हिन्दी" }));
    expect(screen.getByRole("link", { name: /यात्रा योजनाकार/i })).toBeInTheDocument();
  });

  it("renders Journey Planner vertical timeline, clean Route 42 -> Route 17 transfer callout, and honest accessibility warning", async () => {
    window.history.pushState({}, "", "/planner");
    mockFetchHandlers({
      "/api/health": {
        status: "ok",
        service: "Inclusive Urban Mobility AI",
        version: "1.0.0",
        city: "Chhatrapati Sambhajinagar",
        operational_mode: "GIS_PILOT_DEMONSTRATION",
        database_connected: true,
        stops_loaded: 993,
        routes_loaded: 0,
        gemini_configured: true,
        gemini_model: "gemini-3.5-flash-lite",
      },
      "/api/stops/search": PILOT_STOPS,
      "/api/stops": PILOT_STOPS,
      "/api/shelters": [],
      "/api/journeys/search": {
        status: "OK",
        message: "Found 1 journey option.",
        origin_stop: PILOT_STOPS[2],
        destination_stop: PILOT_STOPS[1],
        journeys: [
          {
            journey_id: "demo-transfer-1",
            route_id: 1,
            route_number: "DEMO-42 → DEMO-17",
            route_name: "CIDCO Bus Stand → University Gate",
            direction: "MULTI_LEG",
            route_verification_status: "DEMO_SIMULATED",
            is_demo_simulated: true,
            demo_badge: "DEMO MODE — SIMULATED BUS SCHEDULE",
            next_demo_bus_display: "08:45 AM (in 10 min)",
            following_demo_bus_display: "09:15 AM",
            optimization_tags: ["Fastest", "Lowest Fare"],
            availability_status: "AVAILABLE",
            origin_stop: PILOT_STOPS[2],
            destination_stop: PILOT_STOPS[1],
            ordered_stops: [PILOT_STOPS[2], PILOT_STOPS[0], PILOT_STOPS[1]],
            intermediate_stops: [PILOT_STOPS[0]],
            stop_count: 3,
            transfers: 1,
            route_numbers_used: ["DEMO-42", "DEMO-17"],
            legs: [
              {
                leg_number: 1,
                route_code: "DEMO-42",
                route_name: "CIDCO → Mill Corner",
                direction: "REVERSE",
                boarding_stop: PILOT_STOPS[2],
                alighting_stop: PILOT_STOPS[0],
                stops_timeline: [
                  {
                    sequence: 1,
                    stop: PILOT_STOPS[2],
                    estimated_time_12h: "08:45 AM",
                    distance_from_prev_km: 0,
                    duration_from_prev_minutes: 0,
                    cumulative_distance_km: 0,
                    cumulative_duration_minutes: 0,
                    is_transfer_point: false,
                  },
                  {
                    sequence: 2,
                    stop: PILOT_STOPS[0],
                    estimated_time_12h: "09:13 AM",
                    distance_from_prev_km: 6.24,
                    duration_from_prev_minutes: 28,
                    cumulative_distance_km: 6.24,
                    cumulative_duration_minutes: 28,
                    is_transfer_point: true,
                  },
                ],
                leg_distance_km: 6.24,
                leg_duration_minutes: 28,
                leg_fare_inr: 20,
                fare_slab_label: "5–8 km",
                next_departure_12h: "08:45 AM",
                following_departure_12h: "09:15 AM",
                service_status: "ACTIVE",
              },
              {
                leg_number: 2,
                route_code: "DEMO-17",
                route_name: "Mill Corner → University Gate",
                direction: "FORWARD",
                boarding_stop: PILOT_STOPS[0],
                alighting_stop: PILOT_STOPS[1],
                stops_timeline: [
                  {
                    sequence: 1,
                    stop: PILOT_STOPS[0],
                    estimated_time_12h: "09:20 AM",
                    distance_from_prev_km: 0,
                    duration_from_prev_minutes: 0,
                    cumulative_distance_km: 0,
                    cumulative_duration_minutes: 0,
                    is_transfer_point: true,
                  },
                  {
                    sequence: 2,
                    stop: PILOT_STOPS[1],
                    estimated_time_12h: "09:38 AM",
                    distance_from_prev_km: 1.66,
                    duration_from_prev_minutes: 18,
                    cumulative_distance_km: 1.66,
                    cumulative_duration_minutes: 18,
                    is_transfer_point: false,
                  },
                ],
                leg_distance_km: 1.66,
                leg_duration_minutes: 18,
                leg_fare_inr: 10,
                fare_slab_label: "Up to 3 km",
                next_departure_12h: "09:20 AM",
                service_status: "ACTIVE",
              },
            ],
            transfer_details: [
              {
                transfer_stop: PILOT_STOPS[0],
                from_route: "DEMO-42",
                to_route: "DEMO-17",
                arrival_time_12h: "09:13 AM",
                next_departure_12h: "09:20 AM",
                transfer_wait_minutes: 7,
              },
            ],
            time_breakdown: {
              initial_wait_minutes: 10,
              in_vehicle_minutes: 46,
              transfer_wait_minutes: 7,
              total_journey_minutes: 63,
            },
            fare_breakdown: {
              currency: "INR",
              transfer_policy: "PER_LEG_SUM",
              policy_description: "Sum of leg distance slabs.",
              legs: [
                { leg_number: 1, route_code: "DEMO-42", distance_km: 6.24, slab_label: "5–8 km", fare_inr: 20 },
                { leg_number: 2, route_code: "DEMO-17", distance_km: 1.66, slab_label: "Up to 3 km", fare_inr: 10 },
              ],
              total_fare_inr: 30,
              source_label: "DEMO_SIMULATED",
            },
            total_distance_km: 7.9,
            distance_status: "GIS_HAVERSINE_CALCULATED",
            total_duration_minutes: 46,
            duration_source: "DEMO_SIMULATED",
            duration_status: "DEMO_SIMULATED",
            duration_display: "46 min",
            walking_distance_status: "ESTIMATED",
            fare: {
              verified: false,
              amount: 30,
              currency: "INR",
              display_text: "Estimated fare: ₹30",
            },
            schedule: {
              schedule_available: true,
              is_live_tracking: false,
              estimation_basis: "DEMO_SIMULATED_TIMETABLE",
              frequency_minutes: 30,
              first_departure: "07:45",
              last_departure: "20:45",
              service_days: "Mon-Sat",
              disclaimer: "Scheduled timings.",
            },
            accessibility: {
              commuter_profile: "wheelchair",
              compatibility_status: "UNCONFIRMED",
              wheelchair_confirmed: false,
              step_free_confirmed: false,
              origin_stop_features: [],
              destination_stop_features: [],
              vehicle_features: [],
              warnings: ["Wheelchair accessibility information has not been verified."],
              notes: [],
            },
            recommendation: {
              total_score: 74,
              weights_used: {},
              factor_scores: {},
              reasons: ["Connecting bus option."],
            },
            geometry_note: "Schematic GIS polyline.",
          },
        ],
        data_warnings: [],
      },
    });

    const user = userEvent.setup();
    render(<App />);

    await waitFor(() => {
      expect(screen.getByRole("button", { name: /Find Journeys/i })).not.toBeDisabled();
    });

    await user.click(screen.getByRole("button", { name: /Find Journeys/i }));

    await waitFor(() => {
      expect(screen.getAllByText(/Route 42 → Route 17/i).length).toBeGreaterThanOrEqual(1);
      expect(screen.getByText(/Change from Route 42 to Route 17/i)).toBeInTheDocument();
      expect(screen.getByText("₹30")).toBeInTheDocument();
      expect(screen.getByText("Fastest Journey")).toBeInTheDocument();
      expect(screen.getAllByText(/08:45 AM/i).length).toBeGreaterThanOrEqual(1);
      expect(screen.getAllByText(/09:38 AM/i).length).toBeGreaterThanOrEqual(1);
      expect(
        screen.getByText(/Wheelchair accessibility information has not been verified\./i)
      ).toBeInTheDocument();
      expect(screen.queryByText(/DEMO MODE/i)).not.toBeInTheDocument();
    });
  });

  it("supports AI Assistant two-way voice controls (STT mic + TTS Listen / Pause / Resume / Stop)", async () => {
    window.history.pushState({}, "", "/assistant");

    const speakMock = vi.fn();
    const pauseMock = vi.fn();
    const resumeMock = vi.fn();
    const cancelMock = vi.fn();

    let isSpeaking = false;
    let isPaused = false;

    const fakeSynth = {
      get speaking() {
        return isSpeaking;
      },
      get paused() {
        return isPaused;
      },
      getVoices: () => [{ lang: "en-IN", name: "English India" } as SpeechSynthesisVoice],
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      speak: (utt: SpeechSynthesisUtterance) => {
        isSpeaking = true;
        isPaused = false;
        speakMock(utt);
        utt.onstart?.(new Event("start") as SpeechSynthesisEvent);
      },
      pause: () => {
        isPaused = true;
        pauseMock();
      },
      resume: () => {
        isPaused = false;
        resumeMock();
      },
      cancel: () => {
        isSpeaking = false;
        isPaused = false;
        cancelMock();
      },
    };

    class FakeUtterance {
      text: string;
      lang = "";
      voice: SpeechSynthesisVoice | null = null;
      rate = 1;
      pitch = 1;
      onstart: ((e: Event) => void) | null = null;
      onpause: ((e: Event) => void) | null = null;
      onresume: ((e: Event) => void) | null = null;
      onend: ((e: Event) => void) | null = null;
      onerror: ((e: Event) => void) | null = null;
      constructor(text: string) {
        this.text = text;
      }
    }

    vi.stubGlobal("speechSynthesis", fakeSynth);
    vi.stubGlobal("SpeechSynthesisUtterance", FakeUtterance);

    mockFetchHandlers({
      "/api/health": {
        status: "ok",
        service: "Inclusive Urban Mobility AI",
        version: "1.0.0",
        city: "Chhatrapati Sambhajinagar",
        operational_mode: "GIS_PILOT_DEMONSTRATION",
        database_connected: true,
        stops_loaded: 993,
        routes_loaded: 0,
        gemini_configured: true,
        gemini_model: "gemini-3.5-flash-lite",
      },
      "/api/ai/health": {
        configured: true,
        connected: true,
        model: "gemini-3.5-flash-lite",
        message: "Ready.",
      },
      "/api/ai/chat": {
        status: "OK",
        session_id: "sess-voice",
        language: "en",
        reply: "**Route 17** takes 18 minutes. Estimated fare: ₹10.",
        function_calls_executed: ["find_journey"],
        journeys: [],
        clarification_stops: [],
      },
    });

    const user = userEvent.setup();
    render(<App />);

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /AI Mobility Assistant/i })).toBeInTheDocument();
    });

    const input = screen.getByLabelText(/Ask the AI Mobility Assistant/i);
    await user.type(input, "How can I reach University Gate from Mill Corner?");
    await user.click(screen.getByRole("button", { name: /Send/i }));

    await waitFor(() => {
      expect(screen.getByText(/Estimated fare: ₹10\./i)).toBeInTheDocument();
      expect(screen.getByRole("button", { name: /Listen to response/i })).toBeInTheDocument();
      expect(screen.getByRole("button", { name: /Start voice input/i })).toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: /Listen to response/i }));
    expect(speakMock).toHaveBeenCalledTimes(1);
    const spokenUtterance = speakMock.mock.calls[0][0] as FakeUtterance;
    expect(spokenUtterance.text).not.toContain("**");
    expect(spokenUtterance.text).toContain("rupees 10");

    await user.click(screen.getByRole("button", { name: /Pause reading/i }));
    expect(pauseMock).toHaveBeenCalledTimes(1);

    await user.click(screen.getByRole("button", { name: /Resume reading/i }));
    expect(resumeMock).toHaveBeenCalledTimes(1);

    await user.click(screen.getByRole("button", { name: /Stop reading/i }));
    expect(cancelMock).toHaveBeenCalled();
  });

  it("formats route labels, strips demo phrasing, sanitizes speech, and detects EN/HI/MR locales", () => {
    expect(formatRouteLabel("DEMO-17")).toBe("Route 17");
    expect(formatRouteLabel("DEMO-42 → DEMO-17")).toBe("Route 42 → Route 17");
    expect(formatTagLabel("Direct")).toBe("Fewest Transfers");
    expect(formatTagLabel("Fastest")).toBe("Fastest Journey");
    expect(cleanCommuterCopy("DEMO MODE — SIMULATED: DEMO-17 demo fare ₹10")).toBe(
      "Route 17 estimated fare ₹10"
    );

    expect(sanitizeTextForSpeech("**Hello** `Route 17` — ₹15 ```{\"a\":1}```")).toBe(
      "Hello Route 17 — rupees 15"
    );
    expect(detectSpeechLocale("Your journey takes 18 minutes.", "en")).toBe("en-IN");
    expect(detectSpeechLocale("आपकी बस 18 मिनट में पहुंचेगी और किराया 10 रुपये है।", "hi")).toBe(
      "hi-IN"
    );
    expect(detectSpeechLocale("तुमचा प्रवास १८ मिनिटे आहे आणि भाडे ₹१० आहे.", "en")).toBe("mr-IN");
  });

  it("navigates cleanly to About page", async () => {
    window.history.pushState({}, "", "/about");
    mockFetchHandlers({
      "/api/health": {
        status: "ok",
        service: "Inclusive Urban Mobility AI",
        version: "1.0.0",
        city: "Chhatrapati Sambhajinagar",
        operational_mode: "GIS_PILOT_DEMONSTRATION",
        database_connected: true,
        stops_loaded: 993,
        routes_loaded: 0,
        gemini_configured: true,
        gemini_model: "gemini-3.5-flash-lite",
      },
    });

    render(<App />);
    await waitFor(() => {
      expect(
        screen.getByText(/About Inclusive & Intelligent Urban Mobility/i)
      ).toBeInTheDocument();
    });
  });
});
