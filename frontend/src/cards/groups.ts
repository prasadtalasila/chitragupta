import type { Anchor, CardRow, CardType } from "./types";

// A row whose words start less than this far below its card's first row would draw over that card.
export const NEAR = 64;

// `key`: the row's type and id, unique across types.
export interface Placed {
  key: string;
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
  for (const one of sorted) {
    const last = groups.at(-1);
    if (last && one.anchor.top - last.top < NEAR) last.rows.push(one);
    else groups.push({ key: one.key, top: one.anchor.top, rows: [one] });
  }
  for (const group of groups) group.rows.sort((one, other) => other.row.worst - one.row.worst);
  return groups;
}

export function linesOf(group: Group): string {
  const lines = group.rows.map((one) => one.row.line).filter((line) => line > 0);
  const named = !lines.length ? "Whole draft" : Math.min(...lines) === Math.max(...lines) ? `Line ${lines[0]}` : `Lines ${Math.min(...lines)}–${Math.max(...lines)}`;
  return `${named} · ${group.rows.length}`;
}
