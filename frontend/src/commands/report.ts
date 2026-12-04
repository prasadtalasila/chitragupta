export type Scalar = string | number | boolean | null;

export interface Column {
  key: string;
  label: string;
}

export interface Entry {
  key: string;
  label: string;
  node: Node;
}

export type Node =
  | { kind: "text"; text: string }
  | { kind: "list"; items: Node[] }
  | { kind: "table"; columns: Column[]; rows: string[][] }
  | { kind: "entries"; entries: Entry[] }
  | { kind: "json"; text: string };

export interface Report {
  body: Node;
  empty: boolean;
  command: string | null;
  notes: string[];
}

export const DEPTH = 4;

// Rows a table draws in full; past it only the rows in view are drawn.
export const VIRTUAL_PAST = 200;

const HIDDEN = new Set(["verb", "version", "command", "notes"]);

type Bag = Record<string, unknown>;

function isBag(value: unknown): value is Bag {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

export function labelOf(key: string): string {
  const words = key.replace(/[_-]+/g, " ").trim();
  return words.charAt(0).toUpperCase() + words.slice(1);
}

export function textOf(value: unknown): string {
  if (value === null || value === undefined) return "—";
  if (typeof value === "string") return value;
  if (Array.isArray(value) && !value.some((item) => typeof item === "object" && item !== null)) return value.map(textOf).join(", ");
  return typeof value === "object" ? JSON.stringify(value) : String(value);
}

function columnsOf(items: Bag[]): Column[] | null {
  const keys = [...new Set(items.flatMap((item) => Object.keys(item)))];
  const shared = keys.some((key) => items.every((item) => key in item));
  return shared ? keys.map((key) => ({ key, label: labelOf(key) })) : null;
}

function tableOf(items: unknown[]): Node | null {
  if (!items.every(isBag)) return null;
  const columns = columnsOf(items);
  return columns && { kind: "table", columns, rows: items.map((item) => columns.map((column) => textOf(item[column.key]))) };
}

function entriesOf(bag: Bag, depth: number): Node {
  return {
    kind: "entries",
    entries: Object.entries(bag).map(([key, value]) => ({ key, label: labelOf(key), node: nodeOf(value, depth + 1) })),
  };
}

export function nodeOf(value: unknown, depth = 0): Node {
  if (depth >= DEPTH && typeof value === "object" && value !== null) return { kind: "json", text: JSON.stringify(value, null, 2) };
  if (Array.isArray(value)) return (value.length && tableOf(value)) || { kind: "list", items: value.map((item) => nodeOf(item, depth + 1)) };
  if (isBag(value)) return entriesOf(value, depth);
  return { kind: "text", text: textOf(value) };
}

// The payload's own shape decides the drawing; nothing is ranked, counted or filtered.
export function reportOf(payload: Bag): Report {
  const shown = Object.fromEntries(Object.entries(payload).filter(([key]) => !HIDDEN.has(key)));
  const lists = Object.values(shown).filter(Array.isArray);
  return {
    body: entriesOf(shown, 0),
    empty: lists.length > 0 && lists.every((list) => !list.length),
    command: typeof payload.command === "string" ? payload.command : null,
    notes: Array.isArray(payload.notes) ? payload.notes.map(textOf) : [],
  };
}
