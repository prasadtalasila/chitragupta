
export type Tier = "wide" | "medium" | "narrow";

export const PAPER_MIN = 380;
export const HANDLE = 1;

// #1261: three panes from 1200px, two from 900px, but only while the flexible pane keeps its minimum.
// `side` is the third pane's width, 0 on a two-pane screen.
export function fit(width: number, side: number, agentPx: number): Tier {
  const handles = side ? 2 * HANDLE : HANDLE;
  if (width >= 1200 && width - side - agentPx - handles >= PAPER_MIN) return "wide";
  if (width >= 900 && width - agentPx - HANDLE >= PAPER_MIN) return "medium";
  return "narrow";
}

export function tierFor(width: number, corpusPx: number, agentPx: number): Tier {
  return fit(width, corpusPx, agentPx);
}
