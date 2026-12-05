export type SidePane = "corpus" | "list" | "detail" | "rail" | "subway" | "commands" | "inspector" | "agent";

export const DEFAULTS: Readonly<Record<SidePane, number>> = { corpus: 260, list: 260, detail: 320, rail: 280, subway: 260, commands: 260, inspector: 320, agent: 380 };
export const MINIMUMS: Readonly<Record<SidePane, number>> = { corpus: 200, list: 200, detail: 240, rail: 200, subway: 200, commands: 200, inspector: 240, agent: 280 };
export const STRIP = 40;
// The rail's and the subway's collapsed form is their 56px icon form, not the plain strip.
export const ICON = 56;

export function foldedWidth(pane: SidePane): number {
  return pane === "rail" || pane === "subway" ? ICON : STRIP;
}

export function toPercent(px: number, total: number): number {
  if (total <= 0) return 0;
  return Math.min(100, (px / total) * 100);
}

export function parseWidth(text: string | null, fallback: number): number {
  const px = Number(text || Number.NaN);
  return Number.isFinite(px) && px > 0 ? Math.round(px) : fallback;
}

// A saved width below the minimum is used at the minimum and never written back.
export function clamped(pane: SidePane, px: number, collapsed: boolean): number {
  return collapsed ? foldedWidth(pane) : Math.max(MINIMUMS[pane], px);
}

function above(pane: SidePane, px: number): number {
  return Math.max(0, px - MINIMUMS[pane]);
}

// The shown panes share `room`: an excess comes off each in proportion to its width above its minimum, rounded
// down so the flexible pane keeps at least its own minimum.
export function fitted(px: Record<SidePane, number>, shown: readonly SidePane[], room: number): Record<SidePane, number> {
  const over = shown.reduce((sum, pane) => sum + px[pane], 0) - room;
  if (over <= 0) return px;
  const spare = shown.reduce((sum, pane) => sum + above(pane, px[pane]), 0);
  const out = { ...px };
  for (const pane of shown) out[pane] = Math.floor(px[pane] - (above(pane, px[pane]) * over) / spare);
  return out;
}
