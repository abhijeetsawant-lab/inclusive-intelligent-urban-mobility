/**
 * Professional commuter-facing formatting helpers.
 * Converts internal network identifiers (e.g. "DEMO-17") into clean transit labels ("Route 17")
 * and sanitizes commuter text without altering backend IDs, APIs, or database records.
 */

export function formatRouteLabel(routeCode: string): string {
  if (!routeCode) return "Route";
  return routeCode
    .split("→")
    .map((part) => {
      const trimmed = part.trim();
      const match = trimmed.match(/^DEMO-(\d+[A-Z]?)$/i);
      if (match) return `Route ${match[1]}`;
      if (/^Route\s+/i.test(trimmed)) return trimmed;
      return `Route ${trimmed}`;
    })
    .join(" → ");
}

export function formatRouteShort(routeCode: string): string {
  if (!routeCode) return "";
  return routeCode.replace(/^DEMO-/i, "Route ");
}

export function formatTagLabel(tag: string): string {
  const map: Record<string, string> = {
    Direct: "Fewest Transfers",
    Fastest: "Fastest Journey",
    "Lowest Fare": "Lowest Fare",
    "Shortest Distance": "Shortest Distance",
  };
  return map[tag] || tag;
}

/**
 * Clean up internal backend strings if any appear inside recommendation reasons or notes
 * so commuters see natural public transit terminology.
 */
export function cleanCommuterCopy(text: string): string {
  return text
    .replace(/\bDEMO-(\d+[A-Z]?)\b/gi, "Route $1")
    .replace(/\bDEMO MODE\s*[—–-]\s*SIMULATED BUS SCHEDULE:?\s*/gi, "")
    .replace(/\bDEMO MODE\s*[—–-]\s*SIMULATED:?\s*/gi, "")
    .replace(/\bDEMO_SIMULATED\b/gi, "Mobility Network")
    .replace(
      /Simulated transportation network for MVP demonstration\. Not an official operational bus network\.?/gi,
      ""
    )
    .replace(/Simulated direct route/gi, "Direct bus route")
    .replace(/Simulated transfer option/gi, "Connecting bus option")
    .replace(/Simulated demo fare/gi, "Estimated fare")
    .replace(/Demonstration fare/gi, "Estimated fare")
    .replace(/demo fare/gi, "estimated fare")
    .replace(/demo bus/gi, "scheduled bus")
    .replace(/demo service/gi, "bus service")
    .replace(/simulated demo vehicles/gi, "operating buses")
    .replace(/simulated/gi, "scheduled")
    .replace(/\s{2,}/g, " ")
    .trim();
}
