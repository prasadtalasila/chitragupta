import type { DisplayRow } from "./rows";

// The pane width from which a row fits on one line: CorpusRow's container query uses the same number.
export const WIDE = 320;
export const LINE = 20;
export const PAD = 16;
export const SNIPPET_LINES = 3;

// A first guess only: the list measures each row once it renders.
export function estimate(row: DisplayRow, width: number): number {
  const lines = (width >= WIDE ? 1 : 2) + (row.snippet === null ? 0 : SNIPPET_LINES);
  return PAD + LINE * lines;
}
