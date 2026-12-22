import type { LocationQuery, LocationQueryRaw } from "vue-router";

export interface CitationsSettings {
  // The core's own `NAME:VALUE` expressions, never taken apart but by `nameOf`.
  filters: string[];
  find: string;
  sort: string | null;
  desc: boolean;
  sel: string | null;
}

export function defaults(): CitationsSettings {
  return { filters: [], find: "", sort: null, desc: false, sel: null };
}

function texts(value: LocationQuery[string] | undefined): string[] {
  return (Array.isArray(value) ? value : [value]).filter((one): one is string => typeof one === "string" && one !== "");
}

function text(value: LocationQuery[string] | undefined): string | null {
  return texts(value)[0] ?? null;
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
  };
}

// A fixed order with the defaults left out, so one state has one URL.
export function toSettingsQuery(state: CitationsSettings): LocationQueryRaw {
  const entries: [string, string | string[] | null][] = [
    ["filter", state.filters.length ? state.filters : null],
    ["find", state.find || null],
    ["sort", state.sort],
    ["desc", state.desc ? "1" : null],
    ["sel", state.sel],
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
