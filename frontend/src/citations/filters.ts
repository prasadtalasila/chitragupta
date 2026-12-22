import type { Field } from "@/api/generated/corpus/citations";

import { nameOf } from "./query";

// The grammar's own words, which any kind of field takes.
export const KNOWN = "known";
export const UNKNOWN = "unknown";

// The route's bound on a whole expression, and on `find`.
export const MAX_TEXT = 512;

const TRUTHS = new Map([["true", "yes"], ["yes", "yes"], ["false", "no"], ["no", "no"]]);
const NUMBER = /^-?(\d+(\.\d+)?|\.\d+)(e[-+]?\d+)?$/i;

export interface Filtered {
  name: string;
  label: string;
  kind: Field["kind"] | null;
  expressions: string[];
  values: string[];
}

export interface Bounds {
  from: string;
  to: string;
}

// The core compares by casefold: upper case first turns ß into SS, as that does.
export function fold(text: string): string {
  return text.toUpperCase().toLowerCase();
}

export function same(one: string, other: string): boolean {
  return fold(one) === fold(other);
}

// One entry per name filtered on: the declared ones in the payload's order, then those the file lacks.
export function filteredBy(filters: readonly string[], fields: readonly Field[]): Filtered[] {
  const names = fields.map((field) => field.name);
  const found = new Map<string, Filtered>();
  for (const expression of filters) {
    const name = nameOf(expression, names) ?? expression.split(":", 1)[0]!;
    const field = fields.find((each) => each.name === name);
    const entry = found.get(name) ?? { name, label: field?.label ?? (name || expression), kind: field?.kind ?? null, expressions: [], values: [] };
    entry.expressions.push(expression);
    entry.values.push(expression.slice(name.length + 1).trim());
    found.set(name, entry);
  }
  return [...new Set([...names, ...found.keys()])].flatMap((name) => found.get(name) ?? []);
}

// Null for what two number boxes cannot hold.
export function boundsOf(value: string): Bounds | null {
  const dots = value.indexOf("..");
  const [from, to] = dots < 0 ? [value, value] : [value.slice(0, dots), value.slice(dots + 2)];
  if (!(from || to) || ![from, to].every((end) => end === "" || NUMBER.test(end))) return null;
  return { from, to };
}

function rangeWord(value: string): string {
  const bounds = boundsOf(value);
  if (bounds === null) return value;
  const { from, to } = bounds;
  if (from === to) return from;
  if (!to) return `≥ ${from}`;
  return from ? `${from} to ${to}` : `≤ ${to}`;
}

export function wordOf(kind: Field["kind"] | null, value: string): string {
  const asked = fold(value);
  if (asked === KNOWN || asked === UNKNOWN) return asked;
  if (kind === "boolean") return TRUTHS.get(asked) ?? value;
  return kind === "range" ? rangeWord(value) : value;
}
