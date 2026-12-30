import { useCallback, useEffect, useRef, useState } from "react";
import type { LanguageCode } from "../types/mobility";

export type SpeechStatus = "idle" | "speaking" | "paused";

const LANG_TO_LOCALE: Record<LanguageCode, string> = {
  en: "en-IN",
  hi: "hi-IN",
  mr: "mr-IN",
};

const MARATHI_MARKERS = [
  "आहे",
  "आहेत",
  "पासून",
  "पर्यंत",
  "मध्ये",
  "पुढची",
  "मिनिटे",
  "मिनिटांत",
  "विद्यापीठ",
  "प्रवास",
  "भाडे",
  "सोयीचा",
  "मराठी",
  "ळा",
  "ळ",
  "नाही",
  "तुम्हाला",
  "डेमो",
];

/**
 * Strip Markdown symbols, JSON blocks, and decorative punctuation so speechSynthesis
 * reads natural prose cleanly without saying "asterisk", "hash", or JSON syntax aloud.
 */
export function sanitizeTextForSpeech(raw: string): string {
  return (
    raw
      // Remove fenced code/JSON blocks
      .replace(/```[\s\S]*?```/g, " ")
      // Remove inline code backticks while keeping readable text
      .replace(/`([^`]+)`/g, "$1")
      // Remove markdown links [label](url) -> label
      .replace(/\[([^\]]+)\]\([^)]+\)/g, "$1")
      // Remove bare URLs
      .replace(/https?:\/\/\S+/g, " ")
      // Remove markdown heading/list/table/emphasis symbols
      .replace(/^#{1,6}\s*/gm, "")
      .replace(/[*_~>|]+/g, " ")
      .replace(/^\s*[-•–—]\s+/gm, "")
      // Convert arrow symbol to natural spoken word
      .replace(/→/g, " to ")
      // Replace rupee symbol before numbers cleanly
      .replace(/₹\s*(\d+)/g, "rupees $1")
      // Collapse excessive whitespace
      .replace(/\s+/g, " ")
      .trim()
  );
}

/**
 * Detect speech BCP-47 locale from response text, falling back to UI language.
 * Distinguishes Marathi (mr-IN), Hindi (hi-IN), and Indian English (en-IN).
 */
export function detectSpeechLocale(text: string, fallbackLang: LanguageCode = "en"): string {
  const hasDevanagari = /[\u0900-\u097F]/.test(text);
  if (hasDevanagari) {
    const marathiHits = MARATHI_MARKERS.filter((m) => text.includes(m)).length;
    if (marathiHits >= 1 || fallbackLang === "mr") {
      return "mr-IN";
    }
    return "hi-IN";
  }
  return LANG_TO_LOCALE[fallbackLang] || "en-IN";
}

function findBestVoice(voices: SpeechSynthesisVoice[], locale: string): SpeechSynthesisVoice | null {
  if (!voices.length) return null;
  const target = locale.toLowerCase();
  const baseLang = target.split("-")[0];

  const exact = voices.find((v) => v.lang.toLowerCase() === target);
  if (exact) return exact;

  const prefix = voices.find((v) => v.lang.toLowerCase().startsWith(`${baseLang}-`) || v.lang.toLowerCase() === baseLang);
  if (prefix) return prefix;

  // For Marathi fallback, Hindi voice often pronounces Devanagari far better than English
  if (baseLang === "mr") {
    const hiVoice = voices.find((v) => v.lang.toLowerCase().startsWith("hi"));
    if (hiVoice) return hiVoice;
  }

  return null;
}

export function useSpeechSynthesis() {
  const supported =
    typeof window !== "undefined" &&
    "speechSynthesis" in window &&
    typeof SpeechSynthesisUtterance !== "undefined";

  const [activeId, setActiveId] = useState<string | null>(null);
  const [status, setStatus] = useState<SpeechStatus>("idle");
  const [activeLocale, setActiveLocale] = useState<string>("en-IN");
  const [voiceNotice, setVoiceNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([]);
  const utteranceRef = useRef<SpeechSynthesisUtterance | null>(null);

  useEffect(() => {
    if (!supported) return;
    const synth = window.speechSynthesis;

    const loadVoices = () => {
      const list = synth.getVoices();
      if (list && list.length > 0) {
        setVoices(list);
      }
    };

    loadVoices();
    if (typeof synth.addEventListener === "function") {
      synth.addEventListener("voiceschanged", loadVoices);
    }

    return () => {
      if (typeof synth.removeEventListener === "function") {
        synth.removeEventListener("voiceschanged", loadVoices);
      }
      synth.cancel();
    };
  }, [supported]);

  const stop = useCallback(() => {
    if (!supported) return;
    window.speechSynthesis.cancel();
    utteranceRef.current = null;
    setActiveId(null);
    setStatus("idle");
  }, [supported]);

  const pause = useCallback(() => {
    if (!supported) return;
    if (window.speechSynthesis.speaking && !window.speechSynthesis.paused) {
      window.speechSynthesis.pause();
      setStatus("paused");
    }
  }, [supported]);

  const resume = useCallback(() => {
    if (!supported) return;
    if (window.speechSynthesis.paused) {
      window.speechSynthesis.resume();
      setStatus("speaking");
    }
  }, [supported]);

  const speak = useCallback(
    (id: string, rawText: string, fallbackLang: LanguageCode = "en") => {
      setError(null);
      setVoiceNotice(null);

      if (!supported) {
        setError(
          "Read-aloud voice output is not supported by this browser. The written response remains available above."
        );
        return;
      }

      const cleaned = sanitizeTextForSpeech(rawText);
      if (!cleaned) {
        return;
      }

      const synth = window.speechSynthesis;
      // Starting another response always cancels any previous utterance
      synth.cancel();

      const locale = detectSpeechLocale(rawText, fallbackLang);
      setActiveLocale(locale);

      const availableVoices = voices.length > 0 ? voices : synth.getVoices();
      const chosenVoice = findBestVoice(availableVoices, locale);

      if (availableVoices.length > 0 && !chosenVoice) {
        const langName =
          locale === "mr-IN" ? "Marathi" : locale === "hi-IN" ? "Hindi" : "Indian English";
        setVoiceNotice(
          `No dedicated ${langName} voice is installed on this browser; reading with the default system voice.`
        );
      } else if (
        locale === "mr-IN" &&
        chosenVoice &&
        !chosenVoice.lang.toLowerCase().startsWith("mr")
      ) {
        setVoiceNotice(
          "No dedicated Marathi voice is installed on this browser; using Hindi Devanagari voice fallback."
        );
      }

      try {
        const utterance = new SpeechSynthesisUtterance(cleaned);
        utterance.lang = chosenVoice ? chosenVoice.lang : locale;
        if (chosenVoice) {
          utterance.voice = chosenVoice;
        }
        utterance.rate = 0.98;
        utterance.pitch = 1.0;

        utterance.onstart = () => {
          setActiveId(id);
          setStatus("speaking");
        };
        utterance.onpause = () => {
          setStatus("paused");
        };
        utterance.onresume = () => {
          setStatus("speaking");
        };
        utterance.onend = () => {
          setActiveId(null);
          setStatus("idle");
          utteranceRef.current = null;
        };
        utterance.onerror = (ev) => {
          // Ignore intentional cancellations when switching responses
          if (ev.error === "canceled" || ev.error === "interrupted") {
            return;
          }
          setActiveId(null);
          setStatus("idle");
          setError(
            "Unable to play voice output right now. Your written response remains visible above."
          );
        };

        utteranceRef.current = utterance;
        setActiveId(id);
        setStatus("speaking");
        synth.speak(utterance);
      } catch {
        setActiveId(null);
        setStatus("idle");
        setError("Voice synthesis failed to start. Please try again.");
      }
    },
    [supported, voices]
  );

  return {
    supported,
    activeId,
    status,
    activeLocale,
    voiceNotice,
    error,
    speak,
    pause,
    resume,
    stop,
  };
}
