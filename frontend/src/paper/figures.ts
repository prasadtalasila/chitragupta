import type { ComputedRef, InjectionKey } from "vue";

import type { FigureRecord } from "@/api/generated/draft/figures";

export interface Placed {
  above: FigureRecord[];
  below: FigureRecord[];
}

// The open paper's images by name, dropped with its figure index: enriching again reuses the names.
export type Images = ComputedRef<Map<string, Promise<string>>>;
export const IMAGES: InjectionKey<Images> = Symbol("images");

// How long the reader holds a paper's passages for its figure index and where its PDF is, which have no time limit of
// their own.
export const FIGURES_WAIT_MS = 1000;

const PX_PER_POINT = 96 / 72;
const COLUMN = 640;
const CAPTION = 60;

// Where each figure shows, by passage index. A figure of a hidden passage moves to the next one shown; a focused view
// shows only the figures of its own passages. One with neither an image nor a caption has nothing to show.
export function placed(figures: readonly FigureRecord[], rows: readonly number[], only: boolean): Map<number, Placed> {
  const found = new Map<number, Placed>();
  for (const figure of figures) {
    const before = figure.before ?? null;
    if ((figure.image === null && figure.caption === null) || before === null || !rows.length || (only && !rows.includes(before))) continue;
    const row = rows.find((index) => index >= before);
    const index = row ?? rows.at(-1)!;
    const held = found.get(index) ?? { above: [], below: [] };
    held[row === undefined ? "below" : "above"].push(figure);
    found.set(index, held);
  }
  return found;
}

// A box is in page points, and its vertical axis may run either way.
export function sizeOf(figure: FigureRecord): { width: number; height: number } | null {
  if (!figure.bbox) return null;
  const [left, top, right, bottom] = figure.bbox as [number, number, number, number];
  const width = Math.round(Math.abs(right - left) * PX_PER_POINT);
  const height = Math.round(Math.abs(top - bottom) * PX_PER_POINT);
  return width && height ? { width, height } : null;
}

// Two figures of one passage may both have no image, and a list position moves when short passages show.
export function keyOf(figure: FigureRecord): string {
  return [figure.image, figure.cite, figure.bbox].join(" ");
}

export function heightOf(figure: FigureRecord): number {
  const size = figure.image === null ? null : sizeOf(figure);
  return CAPTION + (size ? Math.round(size.height * Math.min(1, COLUMN / size.width)) : 0);
}
