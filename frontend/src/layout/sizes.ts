export type SidePane = "list" | "rail" | "subway" | "menu" | "files" | "agent";

export const PANE_NAMES: Readonly<Record<SidePane, string>> = {
  list: "results list",
  rail: "draft steps",
  subway: "book pipeline",
  menu: "corpus menu",
  files: "file list",
  agent: "Agent pane",
};

// The side pane the dossier and review pages share is named for what it lists there.
export function paneName(pane: SidePane, screen: string): string {
  return pane === "files" && screen === "review" ? "review list" : PANE_NAMES[pane];
}

// The name a collapsed pane's strip shows down its length.
export const STRIP_NAMES: Readonly<Record<SidePane, string>> = { list: "Results", rail: "Steps", subway: "Pipeline", menu: "Corpus", files: "Files", agent: "Agent" };

export const DEFAULTS: Readonly<Record<SidePane, number>> = { list: 260, rail: 280, subway: 260, menu: 240, files: 260, agent: 380 };
export const MINIMUMS: Readonly<Record<SidePane, number>> = { list: 200, rail: 200, subway: 200, menu: 200, files: 200, agent: 280 };
export const STRIP = 40;
// The rail's, the subway's and the corpus menu's collapsed form is their 56px icon form, not the plain strip.
export const ICON = 56;

export function foldedWidth(pane: SidePane): number {
  return pane === "rail" || pane === "subway" || pane === "menu" ? ICON : STRIP;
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
