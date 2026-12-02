export type SidePane = "corpus" | "agent";

export const DEFAULTS: Readonly<Record<SidePane, number>> = { corpus: 260, agent: 380 };
export const MINIMUMS: Readonly<Record<SidePane, number>> = { corpus: 200, agent: 280 };
export const STRIP = 40;

export function toPercent(px: number, total: number): number {
  if (total <= 0) return 0;
  return Math.min(100, (px / total) * 100);
}

export function parseWidth(text: string | null, fallback: number): number {
  const px = Number(text || Number.NaN);
  return Number.isFinite(px) && px > 0 ? Math.round(px) : fallback;
}
