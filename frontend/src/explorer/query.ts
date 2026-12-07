import type { LocationQuery, LocationQueryRaw } from "vue-router";

export const FIELDS = ["all", "citekey", "author", "title"] as const;
export const SORTS = ["match", "citekey", "title", "authors", "year", "status"] as const;

export type Field = (typeof FIELDS)[number];
export type Sort = (typeof SORTS)[number];

export interface ExplorerQuery {
  q: string;
  in: Field;
  author: string | null;
  status: string | null;
  collection: string | null;
  sort: Sort;
  desc: boolean;
  sel: string | null;
}

function text(value: LocationQuery[string] | undefined): string | null {
  const found = Array.isArray(value) ? value[0] : value;
  return typeof found === "string" && found !== "" ? found : null;
}

function oneOf<T extends string>(value: string | null, allowed: readonly T[]): T | null {
  return allowed.find((item) => item === value) ?? null;
}

export function defaultSort(q: string): Sort {
  return q.trim() ? "match" : "citekey";
}

// Unknown keys and bad values fall back to the defaults, so any URL reads as some state.
export function parseQuery(query: LocationQuery): ExplorerQuery {
  const q = text(query.q) ?? "";
  return {
    q,
    in: oneOf(text(query.in), FIELDS) ?? "all",
    author: text(query.author),
    status: text(query.status),
    collection: text(query.collection),
    sort: oneOf(text(query.sort), SORTS) ?? defaultSort(q),
    desc: text(query.desc) === "1",
    sel: text(query.sel),
  };
}

// A fixed order with the defaults left out, so one state has one URL, which the caches key on.
export function toQuery(state: ExplorerQuery): LocationQueryRaw {
  const entries: [string, string | null][] = [
    ["q", state.q || null],
    ["in", state.in === "all" ? null : state.in],
    ["author", state.author],
    ["status", state.status],
    ["collection", state.collection],
    ["sort", state.sort === defaultSort(state.q) ? null : state.sort],
    ["desc", state.desc ? "1" : null],
    ["sel", state.sel],
  ];
  return Object.fromEntries(entries.filter((entry): entry is [string, string] => entry[1] !== null));
}

// The rows a state lists depend on everything but the selection.
export function rowsKey(state: ExplorerQuery): string {
  return new URLSearchParams(toQuery({ ...state, sel: null }) as Record<string, string>).toString();
}

export function emptyQuery(): ExplorerQuery {
  return parseQuery({});
}

export function readerQuery(state: ExplorerQuery, current: LocationQuery): LocationQueryRaw {
  const section = text(current.section);
  return section === null ? toQuery(state) : { ...toQuery(state), section };
}
