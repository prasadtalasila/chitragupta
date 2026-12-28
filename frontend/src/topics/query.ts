import type { LocationQuery, LocationQueryRaw } from "vue-router";

export const ORIGINS = ["seed", "keyword", "corroborated", "emergent"] as const;
export const FAMILIES = ["overlap", "semantic"] as const;
export const ANSWERS = ["path-overlap", "path-semantic", "why", "grid", "uncovered"] as const;
export const HOPS = ["1", "2", "all"] as const;

export type Origin = (typeof ORIGINS)[number];
export type Family = (typeof FAMILIES)[number];
export type Answer = (typeof ANSWERS)[number];
export type Hops = (typeof HOPS)[number];

export const PATH_TITLES: Readonly<Record<string, string>> = { overlap: "shared papers", semantic: "semantic nearness" };

export const GROUPS = 8;
export const INFLATION = 2;
// The inflations `enrich` stores partitions at: 1.2 to 4.0 by 0.1.
export const INFLATIONS = { min: 1.2, max: 4, step: 0.1 } as const;
export const MANY = 30;
// Every group, in the address: a group may be labelled in any words.
const EVERY = "*";

export interface TopicsSettings {
  pins: string[];
  sel: string | null;
  // Two linked topics whose shared papers are shown; never with `sel`.
  link: [string, string] | null;
  origins: Origin[];
  families: Family[];
  groups: number;
  inflation: number;
  answer: Answer | null;
  q: string;
  hops: Hops;
  // The fewest papers a topic must have.
  papers: number;
  // How many topics the graph draws; null is all of them.
  many: number | null;
  names: boolean;
  // Whether the graph shows the groups, while nothing is pinned, and which of them are open.
  grouped: boolean;
  opened: "all" | string[];
}

export function defaults(): TopicsSettings {
  return {
    pins: [],
    sel: null,
    link: null,
    origins: [...ORIGINS],
    families: [...FAMILIES],
    groups: GROUPS,
    inflation: INFLATION,
    answer: null,
    q: "",
    hops: "1",
    papers: 1,
    many: MANY,
    names: true,
    grouped: false,
    opened: [],
  };
}

function texts(value: LocationQuery[string] | undefined): string[] {
  return (Array.isArray(value) ? value : [value]).filter((one): one is string => typeof one === "string" && one !== "");
}

function text(value: LocationQuery[string] | undefined): string | null {
  return texts(value)[0] ?? null;
}

function oneOf<T extends string>(value: string | null, allowed: readonly T[]): T | null {
  return allowed.find((item) => item === value) ?? null;
}

// In the vocabulary's own order; an empty choice is refused as the pickers refuse it, by falling back to all.
function subset<T extends string>(value: string | null, allowed: readonly T[]): T[] {
  const named = new Set((value ?? "").split(","));
  const found = allowed.filter((item) => named.has(item));
  return found.length ? found : [...allowed];
}

function whole(value: string | null, fallback: number): number {
  const found = Number(value);
  return Number.isInteger(found) && found >= 1 ? found : fallback;
}

function pair(value: LocationQuery[string] | undefined): [string, string] | null {
  const [a, b] = texts(value);
  return a !== undefined && b !== undefined && a !== b ? [a, b] : null;
}

export function inflationOf(value: number): number {
  const clamped = Math.min(INFLATIONS.max, Math.max(INFLATIONS.min, value));
  return Math.round(clamped * 10) / 10;
}

function inflation(value: string | null): number {
  const found = Number(value);
  return value !== null && Number.isFinite(found) ? inflationOf(found) : INFLATION;
}

// Unknown keys and bad values fall back to the defaults, so any URL reads as some state.
export function parseSettings(query: LocationQuery): TopicsSettings {
  const sel = text(query.sel);
  const pins = [...new Set(texts(query.pin))];
  return {
    pins,
    sel,
    link: sel === null ? pair(query.link) : null,
    origins: subset(text(query.origins), ORIGINS),
    families: subset(text(query.edges), FAMILIES),
    groups: whole(text(query.groups), GROUPS),
    inflation: inflation(text(query.inflation)),
    answer: oneOf(text(query.ask), ANSWERS),
    q: text(query.q) ?? "",
    hops: oneOf(text(query.hops), HOPS) ?? "1",
    papers: whole(text(query.papers), 1),
    many: text(query.many) === "all" ? null : whole(text(query.many), MANY),
    names: text(query.names) !== "0",
    grouped: !pins.length && text(query.grouped) === "1",
    opened: text(query.opened) === EVERY ? "all" : [...new Set(texts(query.opened))],
  };
}

function every<T>(chosen: readonly T[], allowed: readonly T[]): boolean {
  return chosen.length === allowed.length;
}

// A fixed order with the defaults left out, so one state has one URL.
export function toSettingsQuery(state: TopicsSettings): LocationQueryRaw {
  const entries: [string, string | string[] | null][] = [
    ["pin", state.pins.length ? state.pins : null],
    ["sel", state.sel],
    ["link", state.link],
    ["origins", every(state.origins, ORIGINS) ? null : state.origins.join(",")],
    ["edges", every(state.families, FAMILIES) ? null : state.families.join(",")],
    ["groups", state.groups === GROUPS ? null : String(state.groups)],
    ["inflation", state.inflation === INFLATION ? null : state.inflation.toFixed(1)],
    ["ask", state.answer],
    ["q", state.q || null],
    ["hops", state.hops === "1" ? null : state.hops],
    ["papers", state.papers === 1 ? null : String(state.papers)],
    ["many", state.many === MANY ? null : String(state.many ?? "all")],
    ["names", state.names ? null : "0"],
    ["grouped", state.grouped ? "1" : null],
    ["opened", state.opened === "all" ? EVERY : state.opened.length ? state.opened : null],
  ];
  return Object.fromEntries(entries.filter((entry): entry is [string, string | string[]] => entry[1] !== null));
}

export function sameQuery(a: LocationQueryRaw, b: LocationQuery): boolean {
  return JSON.stringify(toSettingsQuery(parseSettings(a as LocationQuery))) === JSON.stringify(toSettingsQuery(parseSettings(b)));
}
