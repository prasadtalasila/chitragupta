export const CARDS_MIN = 320;
export const TEXT_MIN = 320;

// The panel's width beside the text in `total` px: the chosen one, less where the text would fall under its minimum.
export function fittedWidth(chosen: number, total: number): number {
  return Math.max(CARDS_MIN, Math.min(chosen, Math.floor(total) - TEXT_MIN));
}
