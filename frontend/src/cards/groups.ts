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

// `key`: kept while the card holds any row it held, or the card is drawn anew and a control in it loses focus or a click.
export interface Group {
  key: string;
  top: number;
  rows: Placed[];
  title?: string;
}

let drawn = 0;

// Runs of nearby rows in the text's order, each run's rows worst first and otherwise in the text's order. Rows that
// name a `group` keep to their own card, whatever is near. `before`: the cards shown until now, whose keys are kept.
export function groupRows(placed: readonly Placed[], before: readonly Group[] = []): Group[] {
  const sorted = [...placed].sort((one, other) => one.anchor.top - other.anchor.top || one.anchor.at - other.anchor.at);
  const groups: Group[] = [];
  const named = new Map<string, Group>();
  let near: Group | undefined;
  for (const one of sorted) {
    const name = one.row.group;
    const found = name === undefined ? undefined : named.get(name);
    if (found) found.rows.push(one);
    else if (name !== undefined) {
      const made: Group = { key: `${one.type.name}:${name}`, top: one.anchor.top, rows: [one], title: one.row.title };
      named.set(name, made);
      groups.push(made);
    } else if (near && one.anchor.top - near.top < NEAR) near.rows.push(one);
    else groups.push((near = { key: "", top: one.anchor.top, rows: [one] }));
  }
  for (const group of groups) group.rows.sort((one, other) => other.row.worst - one.row.worst);
  groups.sort((one, other) => one.top - other.top);
  const held = new Map(before.flatMap((group) => group.rows.map((one) => [one.key, group.key] as const)));
  const taken = new Set(groups.map((group) => group.key));
  for (const group of groups.filter((each) => !each.key)) {
    group.key = group.rows.map((one) => held.get(one.key)).find((key) => key && !taken.has(key)) ?? `card:${drawn++}`;
    taken.add(group.key);
  }
  return groups;
}

export function linesOf(group: Group): string {
  if (group.title) return group.title;
  const lines = group.rows.map((one) => one.row.line).filter((line) => line > 0);
  const named = !lines.length ? "Whole draft" : Math.min(...lines) === Math.max(...lines) ? `Line ${lines[0]}` : `Lines ${Math.min(...lines)}–${Math.max(...lines)}`;
  const open = group.rows.filter((one) => !one.row.settled).length;
  return open ? `${named} · ${open}` : named;
}
