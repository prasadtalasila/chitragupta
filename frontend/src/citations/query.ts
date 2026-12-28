import type { LocationQuery, LocationQueryRaw } from "vue-router";

export const DIRECTIONS = ["both", "cited-by", "cites"] as const;
export type Direction = (typeof DIRECTIONS)[number];
export type Side = Exclude<Direction, "both">;

export const MANY = 30;

export interface CitationsSettings {
  // The core's own `NAME:VALUE` expressions, never taken apart but by `nameOf`.
  filters: string[];
  find: string;
  sort: string | null;
  desc: boolean;
  sel: string | null;
  around: string[];
  direction: Direction;
  minCitedBy: number;
  minCites: number;
  // How many papers the graph draws; null is all of them.
  many: number | null;
  names: boolean;
  fit: boolean;
}

export function defaults(): CitationsSettings {
  return { filters: [], find: "", sort: null, desc: false, sel: null, around: [], direction: "both", minCitedBy: 1, minCites: 1, many: MANY, names: false, fit: false };
}

function texts(value: LocationQuery[string] | undefined): string[] {
  return (Array.isArray(value) ? value : [value]).filter((one): one is string => typeof one === "string" && one !== "");
}

function text(value: LocationQuery[string] | undefined): string | null {
  return texts(value)[0] ?? null;
}

function whole(value: LocationQuery[string] | undefined, otherwise: number): number {
  const found = text(value);
  return found !== null && /^[1-9]\d{0,5}$/.test(found) ? Number(found) : otherwise;
}

// Unknown keys and bad values fall back to the defaults; whether the network has a name is the core's to say.
export function parseSettings(query: LocationQuery): CitationsSettings {
  const sort = text(query.sort);
  return {
    filters: [...new Set(texts(query.filter))],
    find: text(query.find) ?? "",
    sort,
    desc: sort !== null && text(query.desc) === "1",
    sel: text(query.sel),
    around: [...new Set(texts(query.around))],
    direction: DIRECTIONS.find((one) => one === text(query.dir)) ?? "both",
    minCitedBy: whole(query.cited, 1),
    minCites: whole(query.cites, 1),
    many: text(query.many) === "all" ? null : whole(query.many, MANY),
    names: text(query.names) === "1",
    fit: text(query.fit) === "1",
  };
}

// A fixed order with the defaults left out, so one state has one URL.
export function toSettingsQuery(state: CitationsSettings): LocationQueryRaw {
  const start = defaults();
  const changed = <K extends "direction" | "minCitedBy" | "minCites" | "many">(key: K, said: string) => (state[key] === start[key] ? null : said);
  const entries: [string, string | string[] | null][] = [
    ["filter", state.filters.length ? state.filters : null],
    ["find", state.find || null],
    ["sort", state.sort],
    ["desc", state.desc ? "1" : null],
    ["sel", state.sel],
    ["around", state.around.length ? state.around : null],
    ["dir", changed("direction", state.direction)],
    ["cited", changed("minCitedBy", String(state.minCitedBy))],
    ["cites", changed("minCites", String(state.minCites))],
    ["many", changed("many", String(state.many ?? "all"))],
    ["names", state.names ? "1" : null],
    ["fit", state.fit ? "1" : null],
  ];
  return Object.fromEntries(entries.filter((entry): entry is [string, string | string[]] => entry[1] !== null));
}

export function sameQuery(a: LocationQueryRaw, b: LocationQuery): boolean {
  return JSON.stringify(parseSettings(a as LocationQuery)) === JSON.stringify(parseSettings(b));
}

// The longest declared name the expression starts with, as the core reads it: a name may hold a colon.
// Else what stands before the first colon, which a link may leave out.
export function nameOf(expression: string, names: readonly string[]): string {
  return names.filter((name) => expression.startsWith(`${name}:`)).sort((a, b) => b.length - a.length)[0] ?? expression.split(":", 1)[0]!;
}
