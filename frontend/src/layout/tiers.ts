export type Tier = "wide" | "medium" | "narrow";

export const PAPER_MIN = 380;
export const HANDLE = 1;

// #1261: three panes from 1200px, two from 900px, but only while the Paper keeps its minimum.
export function tierFor(width: number, corpusPx: number, agentPx: number): Tier {
  if (width >= 1200 && width - corpusPx - agentPx - 2 * HANDLE >= PAPER_MIN) return "wide";
  if (width >= 900 && width - agentPx - HANDLE >= PAPER_MIN) return "medium";
  return "narrow";
}
