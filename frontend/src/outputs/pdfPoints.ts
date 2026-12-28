// PDF points from the page's bottom-left corner, as a parse records a passage's box.
export type Box = readonly [left: number, top: number, right: number, bottom: number];
export type Point = readonly [x: number, y: number];

export interface Rect {
  left: number;
  top: number;
  width: number;
  height: number;
}

// The most the server takes at once.
export const MAX_POINTS = 200;

const tenth = (value: number) => Math.round(value * 10) / 10;

function thinned<T>(all: readonly T[]): readonly T[] {
  if (all.length <= MAX_POINTS) return all;
  return Array.from({ length: MAX_POINTS }, (_, at) => all[Math.round((at * (all.length - 1)) / (MAX_POINTS - 1))]!);
}

// Measured on the sheet as drawn, not through pdf.js, so a cropped or rotated page is no special case.
export function pointsOf(rects: readonly Rect[], sheet: Rect, scale: number): Point[] {
  const centres = rects
    .filter((rect) => rect.width > 0 && rect.height > 0)
    .map((rect) => [rect.left + rect.width / 2 - sheet.left, sheet.top + sheet.height - rect.top - rect.height / 2] as const)
    .filter(([x, y]) => x >= 0 && x <= sheet.width && y >= 0 && y <= sheet.height);
  return thinned(centres).map(([x, y]) => [tenth(x / scale), tenth(y / scale)] as const);
}

export function placeOf([left, top, right, bottom]: Box, scale: number, sheetHeight: number): Record<"left" | "top" | "width" | "height", string> {
  const high = Math.max(top, bottom);
  const low = Math.min(top, bottom);
  return { left: `${left * scale}px`, top: `${sheetHeight - high * scale}px`, width: `${(right - left) * scale}px`, height: `${(high - low) * scale}px` };
}
