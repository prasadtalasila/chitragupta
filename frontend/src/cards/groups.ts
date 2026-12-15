import type { Anchor, CardRow, CardType } from "./types";

// A row whose words start less than this far below the previous row's would draw its card over that one.
export const NEAR = 64;

export interface Placed {
  row: CardRow;
  type: CardType;
  anchor: Anchor;
}

export interface Group {
  key: string;
  top: number;
  rows: Placed[];
}

// Runs of nearby rows in the text's order, each run's rows worst first and otherwise in the text's order.
export function groupRows(placed: readonly Placed[]): Group[] {
  const sorted = [...placed].sort((one, other) => one.anchor.top - other.anchor.top || one.anchor.at - other.anchor.at);
  const groups: Group[] = [];
  let last = -Infinity;
  for (const one of sorted) {
    if (one.anchor.top - last < NEAR) groups.at(-1)!.rows.push(one);
    else groups.push({ key: one.row.id, top: one.anchor.top, rows: [one] });
    last = one.anchor.top;
  }
  for (const group of groups) group.rows.sort((one, other) => other.row.worst - one.row.worst);
  return groups;
}

export function linesOf(group: Group): string {
  const lines = group.rows.map((one) => one.row.line).filter((line) => line > 0);
  if (!lines.length) return "Whole draft";
  const [first, last] = [Math.min(...lines), Math.max(...lines)];
  return first === last ? `Line ${first}` : `Lines ${first}–${last}`;
}
