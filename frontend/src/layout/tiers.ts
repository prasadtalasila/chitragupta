export type Tier = "wide" | "medium" | "narrow";

export const PAPER_MIN = 380;
export const HANDLE = 1;
// From here the top bar has room for the version and the search box's shortcut hint beside a long title.
export const ROOMY_BAR = 1400;
// Home's width from which Continue, three fifths of it, leaves 45 characters of a draft's name beside both marks and the menu.
export const HOME_COLUMNS = 960;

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

// Whether a side pane that yields is drawn in its icon form, for this layout only and never saved: always in the
// middle tier, and in the wide tier while `taken`, the other panes' widths and handles, leaves the flexible pane
// less than its minimum. It yields before any saved width is shrunk to fit.
export function yieldsAt(tier: Tier, width: number, taken: number): boolean {
  return tier === "medium" || (tier === "wide" && width - taken < PAPER_MIN);
}
