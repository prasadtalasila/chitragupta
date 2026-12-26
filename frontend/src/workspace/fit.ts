// The px the first `count` take with `gap` between them.
export const taken = (widths: readonly number[], count: number, gap: number): number => widths.slice(0, count).reduce((sum, width) => sum + width + gap, -gap);

// How many tools, from the left, fit `room` px with `gap` between them; when not all do, or the menu is there anyway
// (`forced`), the menu's `more` px are kept free after them.
export function fitting(widths: readonly number[], room: number, more: number, gap: number, forced: boolean): number {
  if (!forced && taken(widths, widths.length, gap) <= room) return widths.length;
  let count = widths.length;
  while (count > 0 && taken(widths, count, gap) + gap + more > room) count--;
  return count;
}
