import React, { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  Bot,
  CheckCircle2,
  Loader2,
  Mic,
  MicOff,
  Pause,
  Play,
  RefreshCw,
  Send,
  Sparkles,
  Square,
  User,
  Volume2,
} from "lucide-react";
import { JourneyCard } from "../components/JourneyCard";
import { StatusBadge } from "../components/StatusBadge";
import { useLanguage } from "../hooks/useLanguage";
import { detectSpeechLocale, useSpeechSynthesis } from "../hooks/useSpeechSynthesis";
import { mobilityApi } from "../services/api";
import type {
  AIChatResponse,
  AIHealthResponse,
  ChatMessage,
  GISDemonstrationContext,
  JourneyOption,
  LanguageCode,
  Stop,
} from "../types/mobility";
import { cleanCommuterCopy } from "../utils/formatters";

interface ConversationTurn {
  id: string;
  role: "user" | "assistant";
  content: string;
  status?: AIChatResponse["status"];
  toolsExecuted?: string[];
  journeys?: JourneyOption[];
  gisContext?: GISDemonstrationContext | null;
  clarificationStops?: Stop[];
  fallbackNotice?: string | null;
}

interface SpeechRecognitionAlternativeLike {
  transcript: string;
}

interface SpeechRecognitionResultLike {
  isFinal: boolean;
  0: SpeechRecognitionAlternativeLike;
}

interface SpeechRecognitionEventLike {
  results: ArrayLike<SpeechRecognitionResultLike>;
}

interface SpeechRecognitionErrorEventLike {
  error: string;
}

interface SpeechRecognitionLike {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  onstart: (() => void) | null;
  onend: (() => void) | null;
  onresult: ((e: SpeechRecognitionEventLike) => void) | null;
  onerror: ((e: SpeechRecognitionErrorEventLike) => void) | null;
  start: () => void;
  stop: () => void;
}

const SPEECH_LOCALE: Record<LanguageCode, string> = {
  en: "en-IN",
  hi: "hi-IN",
  mr: "mr-IN",
};

const SUGGESTED_QUESTIONS = [
  "How can I reach University Gate from Mill Corner?",
  "Mill Corner to CIDCO",
  "Can I go directly without changing buses?",
  "Which is cheaper?",
  "When is the next bus?",
  "Explain in Marathi.",
  "Is this journey wheelchair accessible?",
];

/**
 * Cleanly render simple Markdown bold/headings/bullets from Gemini replies without raw symbols.
 */
function FormattedReply({ text }: { text: string }) {
  const cleaned = cleanCommuterCopy(text).replace(/\s+\*\s+(?=\*\*)/g, "\n* ");
  const lines = cleaned.split(/\r?\n/);

  const renderInline = (line: string) => {
    const parts = line.split(/(\*\*[^*]+\*\*)/g);
    return parts.map((part, idx) => {
      if (part.startsWith("**") && part.endsWith("**")) {
        return (
          <strong key={idx} className="font-semibold text-navy-900">
            {part.slice(2, -2)}
          </strong>
        );
      }
      return <React.Fragment key={idx}>{part.replace(/^[*_]+|[*_]+$/g, "")}</React.Fragment>;
    });
  };

  return (
    <div className="space-y-1.5 text-sm leading-relaxed text-slate-800">
      {lines.map((rawLine, idx) => {
        const trimmed = rawLine.trim();
        if (!trimmed) return <div key={idx} className="h-1" />;

        if (/^#{1,4}\s+/.test(trimmed)) {
          return (
            <div key={idx} className="pt-1 text-sm font-bold text-navy-900">
              {renderInline(trimmed.replace(/^#{1,4}\s+/, ""))}
            </div>
          );
        }

        if (/^[-*•]\s+/.test(trimmed)) {
          return (
            <div key={idx} className="flex items-start gap-2 pl-1">
              <span className="mt-2 h-1.5 w-1.5 rounded-full bg-teal-600 shrink-0" />
              <span>{renderInline(trimmed.replace(/^[-*•]\s+/, ""))}</span>
            </div>
          );
        }

        return <p key={idx}>{renderInline(trimmed)}</p>;
      })}
    </div>
  );
}

export function AssistantPage() {
  const { language, t } = useLanguage();
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [turns, setTurns] = useState<ConversationTurn[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);

  const [aiHealth, setAiHealth] = useState<AIHealthResponse | null>(null);
  const [checkingLive, setCheckingLive] = useState(false);

  // Voice Input (Web Speech API STT — transcribes into editable input; user presses Send manually)
  const [isListening, setIsListening] = useState(false);
  const [recognizedPreview, setRecognizedPreview] = useState<string | null>(null);
  const [voiceError, setVoiceError] = useState<string | null>(null);
  const recognitionRef = useRef<SpeechRecognitionLike | null>(null);

  // Voice Output (Web Speech API TTS — Listen / Pause / Resume / Stop)
  const tts = useSpeechSynthesis();

  const speechSupported =
    typeof window !== "undefined" &&
    Boolean(
      (window as unknown as { SpeechRecognition?: unknown; webkitSpeechRecognition?: unknown })
        .SpeechRecognition ||
        (window as unknown as { SpeechRecognition?: unknown; webkitSpeechRecognition?: unknown })
          .webkitSpeechRecognition
    );

  useEffect(() => {
    mobilityApi
      .getAIHealth(false)
      .then(setAiHealth)
      .catch(() =>
        setAiHealth({
          configured: false,
          connected: false,
          model: "unknown",
          message: "Unable to contact the AI service right now. Manual Journey Planner is ready.",
        })
      );

    return () => {
      if (recognitionRef.current) {
        try {
          recognitionRef.current.stop();
        } catch {
          // ignore cleanup errors
        }
      }
    };
  }, []);

  const handleToggleVoice = () => {
    setVoiceError(null);
    if (!speechSupported) {
      setVoiceError(
        "Voice input requires a browser supporting the Web Speech API (such as Chrome or Edge)."
      );
      return;
    }

    if (isListening && recognitionRef.current) {
      recognitionRef.current.stop();
      setIsListening(false);
      return;
    }

    const SpeechCtor =
      (window as unknown as { SpeechRecognition?: new () => SpeechRecognitionLike })
        .SpeechRecognition ||
      (window as unknown as { webkitSpeechRecognition?: new () => SpeechRecognitionLike })
        .webkitSpeechRecognition;

    if (!SpeechCtor) {
      setVoiceError("Web Speech API is unavailable in this browser.");
      return;
    }

    tts.stop();

    try {
      const recognition = new SpeechCtor();
      recognition.lang = SPEECH_LOCALE[language] || "en-IN";
      recognition.interimResults = true;
      recognition.continuous = false;

      recognition.onstart = () => {
        setIsListening(true);
        setRecognizedPreview("");
        setVoiceError(null);
      };
      recognition.onend = () => {
        setIsListening(false);
      };
      recognition.onerror = (ev) => {
        setIsListening(false);
        if (ev.error === "not-allowed" || ev.error === "service-not-allowed") {
          setVoiceError(
            "Microphone permission was denied. Please allow microphone access in your browser settings and try again."
          );
        } else if (ev.error === "no-speech") {
          setVoiceError("No speech was detected. Please speak closer to the microphone and try again.");
        } else if (ev.error !== "aborted") {
          setVoiceError("Voice input encountered an issue. You can type your message directly below.");
        }
      };
      recognition.onresult = (ev) => {
        let combined = "";
        for (let i = 0; i < ev.results.length; i++) {
          combined += ev.results[i][0].transcript;
        }
        const cleaned = combined.trim();
        // Populate editable input box ONLY — user reviews and clicks Send manually
        setRecognizedPreview(cleaned);
        setInput(cleaned);
      };

      recognitionRef.current = recognition;
      recognition.start();
    } catch {
      setIsListening(false);
      setVoiceError("Could not start voice recognition. Please type your message below.");
    }
  };

  const handleVerifyLive = async () => {
    setCheckingLive(true);
    try {
      const res = await mobilityApi.getAIHealth(true);
      setAiHealth(res);
    } catch {
      setAiHealth({
        configured: false,
        connected: false,
        model: "unknown",
        message: "Live AI status check could not reach the backend server.",
      });
    } finally {
      setCheckingLive(false);
    }
  };

  const sendMessage = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || sending) return;

    if (isListening && recognitionRef.current) {
      recognitionRef.current.stop();
      setIsListening(false);
    }
    setRecognizedPreview(null);
    tts.stop();

    const userTurn: ConversationTurn = {
      id: `u-${Date.now()}`,
      role: "user",
      content: trimmed,
    };
    const history: ChatMessage[] = turns.map((turn) => ({
      role: turn.role,
      content: turn.content,
    }));

    setTurns((prev) => [...prev, userTurn]);
    setInput("");
    setSending(true);

    try {
      const res = await mobilityApi.chatWithAI({
        message: trimmed,
        session_id: sessionId,
        language,
        history,
      });
      setSessionId(res.session_id);
      setTurns((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: "assistant",
          content: res.reply,
          status: res.status,
          toolsExecuted: res.function_calls_executed,
          journeys: res.journeys,
          gisContext: res.gis_context,
          clarificationStops: res.clarification_stops,
          fallbackNotice: res.fallback_notice,
        },
      ]);
    } catch {
      setTurns((prev) => [
        ...prev,
        {
          id: `err-${Date.now()}`,
          role: "assistant",
          status: "AI_UNAVAILABLE",
          content:
            "The AI assistant is temporarily unavailable. You can plan your trip directly using the Journey Planner.",
          fallbackNotice:
            "All routes, bus timings, and estimated fares remain available in the Journey Planner.",
        },
      ]);
    } finally {
      setSending(false);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    void sendMessage(input);
  };

  const handleReset = () => {
    tts.stop();
    setTurns([]);
    setSessionId(null);
    setRecognizedPreview(null);
  };

  return (
    <div className="space-y-5">
      {/* Clean Assistant Header */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2.5">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-teal-50 text-teal-700 border border-teal-200">
                <Sparkles className="h-5 w-5" aria-hidden="true" />
              </div>
              <h1 className="text-2xl font-bold text-navy-900">{t("assistantTitle")}</h1>
              {aiHealth?.configured && (
                <StatusBadge
                  status={aiHealth.connected === false ? "UNAVAILABLE" : "AVAILABLE"}
                  label={aiHealth.connected === false ? "Offline" : "Ready"}
                />
              )}
            </div>
            <p className="text-sm text-slate-600">
              {t("assistantSubtitle")} Supports voice input and read-aloud playback.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={handleVerifyLive}
              disabled={checkingLive}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-navy-900 hover:bg-slate-50 min-h-[40px]"
            >
              {checkingLive ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <CheckCircle2 className="h-3.5 w-3.5 text-teal-700" />
              )}
              {t("verifyAiBtn")}
            </button>
            <button
              type="button"
              onClick={handleReset}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100 min-h-[40px]"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              {t("clearChat")}
            </button>
          </div>
        </div>

        {aiHealth && !aiHealth.configured && (
          <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-950 flex flex-wrap items-center justify-between gap-2">
            <span>{aiHealth.message}</span>
            <Link to="/planner" className="font-semibold underline text-navy-900">
              Open Journey Planner →
            </Link>
          </div>
        )}
      </section>

      {/* Suggested Commuter Questions */}
      <div className="space-y-1.5">
        <div className="text-xs font-semibold text-slate-500">Suggested questions:</div>
        <div className="flex flex-wrap gap-2">
          {SUGGESTED_QUESTIONS.map((q) => (
            <button
              key={q}
              type="button"
              onClick={() => void sendMessage(q)}
              disabled={sending}
              className="rounded-full border border-slate-200 bg-white px-3.5 py-1.5 text-xs font-medium text-slate-700 hover:border-teal-600 hover:bg-teal-50/50 hover:text-teal-900 transition-colors"
            >
              {q}
            </button>
          ))}
        </div>
      </div>

      {/* TTS Global Notice / Error */}
      {tts.voiceNotice && (
        <div
          role="status"
          className="rounded-xl border border-sky-200 bg-sky-50 px-4 py-2 text-xs text-sky-900"
        >
          {tts.voiceNotice}
        </div>
      )}
      {tts.error && (
        <div
          role="alert"
          className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-2 text-xs text-amber-950"
        >
          {tts.error}
        </div>
      )}

      {/* Clean Conversation History */}
      <section
        aria-label="Conversation history"
        className="rounded-2xl border border-slate-200 bg-white p-5 sm:p-6 shadow-sm min-h-[340px] space-y-5"
      >
        {turns.length === 0 ? (
          <div className="py-12 text-center max-w-xl mx-auto space-y-3">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-teal-50 text-teal-700 border border-teal-200">
              <Bot className="h-6 w-6" />
            </div>
            <h2 className="text-base font-bold text-navy-900">
              How can I help with your journey today?
            </h2>
            <p className="text-xs leading-relaxed text-slate-500">
              Ask about routes, bus timings, estimated fares, transfers, or accessibility in{" "}
              <strong>English, Hindi, or Marathi</strong>. Use the microphone button to speak, or
              click <strong>Listen</strong> on any reply to hear it read aloud.
            </p>
          </div>
        ) : (
          turns.map((turn) => {
            const isThisSpeaking = tts.activeId === turn.id && tts.status === "speaking";
            const isThisPaused = tts.activeId === turn.id && tts.status === "paused";
            const displayText =
              turn.role === "assistant" ? cleanCommuterCopy(turn.content) : turn.content;
            const detectedLocale =
              turn.role === "assistant" ? detectSpeechLocale(displayText, language) : "en-IN";

            return (
              <div key={turn.id} className="space-y-3">
                <div
                  className={`flex items-start gap-3 ${
                    turn.role === "user" ? "justify-end" : "justify-start"
                  }`}
                >
                  {turn.role === "assistant" && (
                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-teal-700 text-white shadow-xs">
                      <Bot className="h-4 w-4" />
                    </div>
                  )}

                  <div
                    className={`max-w-3xl rounded-2xl px-4 py-3.5 ${
                      turn.role === "user"
                        ? "bg-navy-900 text-white text-sm leading-relaxed rounded-tr-sm"
                        : turn.status === "AI_UNAVAILABLE"
                        ? "border border-amber-200 bg-amber-50 text-amber-950 rounded-tl-sm"
                        : "border border-slate-200 bg-slate-50/80 text-slate-900 rounded-tl-sm"
                    }`}
                  >
                    {turn.role === "user" ? (
                      <p className="whitespace-pre-wrap">{turn.content}</p>
                    ) : (
                      <FormattedReply text={turn.content} />
                    )}

                    {/* Per-Response Voice Output (Listen / Pause / Resume / Stop) */}
                    {turn.role === "assistant" && (
                      <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-slate-200/80 pt-2.5">
                        {!isThisSpeaking && !isThisPaused && (
                          <button
                            type="button"
                            onClick={() => tts.speak(turn.id, displayText, language)}
                            aria-label="Listen to response"
                            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-semibold text-teal-800 hover:border-teal-400 hover:bg-teal-50 transition-colors"
                          >
                            <Volume2 className="h-3.5 w-3.5" aria-hidden="true" />
                            Listen
                          </button>
                        )}

                        {isThisSpeaking && (
                          <>
                            <button
                              type="button"
                              onClick={tts.pause}
                              aria-label="Pause reading"
                              className="inline-flex items-center gap-1.5 rounded-lg border border-amber-300 bg-amber-50 px-2.5 py-1 text-xs font-semibold text-amber-900 hover:bg-amber-100"
                            >
                              <Pause className="h-3.5 w-3.5" aria-hidden="true" />
                              Pause
                            </button>
                            <button
                              type="button"
                              onClick={tts.stop}
                              aria-label="Stop reading"
                              className="inline-flex items-center gap-1.5 rounded-lg border border-rose-200 bg-rose-50 px-2.5 py-1 text-xs font-semibold text-rose-800 hover:bg-rose-100"
                            >
                              <Square className="h-3 w-3" aria-hidden="true" />
                              Stop
                            </button>
                            <span className="inline-flex items-center gap-1.5 text-[11px] font-medium text-teal-800">
                              <span className="h-2 w-2 rounded-full bg-teal-600 animate-pulse" />
                              Reading aloud ({tts.activeLocale})
                            </span>
                          </>
                        )}

                        {isThisPaused && (
                          <>
                            <button
                              type="button"
                              onClick={tts.resume}
                              aria-label="Resume reading"
                              className="inline-flex items-center gap-1.5 rounded-lg border border-teal-300 bg-teal-50 px-2.5 py-1 text-xs font-semibold text-teal-900 hover:bg-teal-100"
                            >
                              <Play className="h-3.5 w-3.5" aria-hidden="true" />
                              Resume
                            </button>
                            <button
                              type="button"
                              onClick={tts.stop}
                              aria-label="Stop reading"
                              className="inline-flex items-center gap-1.5 rounded-lg border border-rose-200 bg-rose-50 px-2.5 py-1 text-xs font-semibold text-rose-800 hover:bg-rose-100"
                            >
                              <Square className="h-3 w-3" aria-hidden="true" />
                              Stop
                            </button>
                            <span className="text-[11px] text-slate-500">Paused</span>
                          </>
                        )}

                        <span className="ml-auto text-[11px] text-slate-400">
                          {detectedLocale}
                        </span>
                      </div>
                    )}

                    {turn.fallbackNotice && (
                      <div className="mt-2.5 flex items-center gap-1.5 text-xs font-semibold text-amber-900">
                        <AlertTriangle className="h-3.5 w-3.5" />
                        <span>{turn.fallbackNotice}</span>
                        <Link to="/planner" className="underline ml-1">
                          Open Journey Planner
                        </Link>
                      </div>
                    )}

                    {turn.clarificationStops && turn.clarificationStops.length > 0 && (
                      <div className="mt-3 space-y-1.5">
                        <div className="text-xs font-semibold text-slate-700">
                          Which stop did you mean?
                        </div>
                        <div className="flex flex-wrap gap-1.5">
                          {turn.clarificationStops.map((st) => (
                            <button
                              key={st.id}
                              type="button"
                              onClick={() => void sendMessage(`Use stop ${st.name}`)}
                              className="rounded-lg border border-teal-600 bg-white px-2.5 py-1 text-xs font-semibold text-teal-800 hover:bg-teal-50"
                            >
                              {st.name}
                            </button>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>

                  {turn.role === "user" && (
                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-slate-200 text-navy-900">
                      <User className="h-4 w-4" />
                    </div>
                  )}
                </div>

                {/* Grounded Journey Result Cards */}
                {turn.journeys && turn.journeys.length > 0 && (
                  <div className="pl-0 sm:pl-11 space-y-3">
                    {turn.journeys.map((j) => (
                      <JourneyCard key={j.journey_id} journey={j} />
                    ))}
                  </div>
                )}

                {/* Unconnected Stop Pair Context */}
                {turn.gisContext && (!turn.journeys || turn.journeys.length === 0) && (
                  <div className="pl-0 sm:pl-11">
                    <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-xs text-slate-700 space-y-1">
                      <div className="font-bold text-navy-900">No connected bus route found</div>
                      <p>
                        Straight-line distance between stops:{" "}
                        <strong>{turn.gisContext.straight_line_distance_km} km</strong>. Route and
                        fare details are not currently available for this stop pair.
                      </p>
                    </div>
                  </div>
                )}
              </div>
            );
          })
        )}

        {sending && (
          <div className="flex items-center gap-2 text-xs text-slate-600 pl-2">
            <Loader2 className="h-4 w-4 animate-spin text-teal-700" />
            Checking routes, bus timings, and estimated fares...
          </div>
        )}
      </section>

      {/* Voice Input Recording & Preview Bar */}
      {isListening && (
        <div
          role="status"
          className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-950 flex flex-wrap items-center justify-between gap-2"
        >
          <div className="flex items-center gap-2.5 font-semibold">
            <span className="relative flex h-3 w-3">
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-rose-500 opacity-75" />
              <span className="relative inline-flex rounded-full h-3 w-3 bg-rose-600" />
            </span>
            <span>
              Listening ({SPEECH_LOCALE[language]})... Speak naturally, then review and press Send.
            </span>
          </div>
          <button
            type="button"
            onClick={handleToggleVoice}
            className="rounded-lg bg-rose-700 px-3 py-1.5 text-xs font-bold text-white hover:bg-rose-800"
          >
            Stop Recording
          </button>
        </div>
      )}

      {recognizedPreview && !isListening && (
        <div
          role="status"
          className="rounded-xl border border-teal-200 bg-teal-50 px-4 py-2 text-xs text-teal-950 flex flex-wrap items-center justify-between gap-2"
        >
          <span>
            <strong>Captured voice text:</strong> &ldquo;{recognizedPreview}&rdquo; — edit if
            needed and press <strong>Send</strong>.
          </span>
          <button
            type="button"
            onClick={() => setRecognizedPreview(null)}
            className="text-teal-800 font-semibold underline"
          >
            Dismiss
          </button>
        </div>
      )}

      {voiceError && (
        <div
          role="alert"
          className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-950"
        >
          {voiceError}
        </div>
      )}

      {/* Message Input Bar */}
      <form
        onSubmit={handleSubmit}
        className="flex flex-col gap-2 sm:flex-row rounded-2xl border border-slate-200 bg-white p-3 shadow-sm"
      >
        <label htmlFor="ai-message-input" className="sr-only">
          Ask the AI Mobility Assistant
        </label>
        <input
          id="ai-message-input"
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={t("assistantPlaceholder")}
          disabled={sending}
          className="flex-1 rounded-xl border border-slate-300 px-4 py-3 text-sm text-navy-900 min-h-[46px]"
        />
        <button
          type="button"
          onClick={handleToggleVoice}
          disabled={sending}
          aria-label={isListening ? "Stop voice input" : "Start voice input"}
          aria-pressed={isListening}
          title={`Voice input (${SPEECH_LOCALE[language]}) — review text before sending`}
          className={`inline-flex items-center justify-center gap-1.5 rounded-xl border px-4 py-3 text-sm font-semibold transition-colors min-h-[46px] ${
            isListening
              ? "border-rose-600 bg-rose-600 text-white"
              : "border-slate-300 bg-slate-50 text-navy-900 hover:bg-slate-100"
          }`}
        >
          {isListening ? (
            <>
              <MicOff className="h-4 w-4" aria-hidden="true" />
              <span>Stop Mic</span>
            </>
          ) : (
            <>
              <Mic className="h-4 w-4 text-teal-700" aria-hidden="true" />
              <span>Voice ({language.toUpperCase()})</span>
            </>
          )}
        </button>
        <button
          type="submit"
          disabled={sending || !input.trim()}
          className="inline-flex items-center justify-center gap-2 rounded-xl bg-teal-700 px-6 py-3 text-sm font-bold text-white hover:bg-teal-800 disabled:opacity-50 min-h-[46px]"
        >
          <Send className="h-4 w-4" aria-hidden="true" />
          {t("sendMessage")}
        </button>
      </form>
    </div>
  );
}
