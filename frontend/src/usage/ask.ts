import type { LocationQuery, RouteLocationRaw } from "vue-router";

export type Verdict = "kept" | "rejected" | "cited" | "contested";
export type Group = "paper" | "draft" | "topic";

export interface UsageAsk {
  paper?: string;
  draft?: string;
  topic?: string;
  verdict?: Verdict;
  q?: string;
  group?: Group;
  limit: number;
}

export const VERDICTS: readonly Verdict[] = ["kept", "rejected", "cited", "contested"];
export const GROUPS: readonly Group[] = ["paper", "draft", "topic"];
export const DEFAULT_LIMIT = 20;
export const USAGE_KEYS = ["paper", "draft", "topic", "verdict", "q", "group", "limit", "ask"] as const;

function one(query: LocationQuery, key: string): string | undefined {
  const raw = query[key];
  const value = Array.isArray(raw) ? raw[0] : raw;
  return value ? value : undefined;
}

function oneOf<T extends string>(allowed: readonly T[], value: string | undefined): T | undefined {
  return allowed.find((found) => found === value);
}

export function askOf(query: LocationQuery): UsageAsk {
  const limit = Number(one(query, "limit"));
  const ask: UsageAsk = { limit: Number.isInteger(limit) && limit > 0 ? limit : DEFAULT_LIMIT };
  const fields = { paper: one(query, "paper"), draft: one(query, "draft"), topic: one(query, "topic"), q: one(query, "q") };
  for (const [name, value] of Object.entries(fields)) if (value) Object.assign(ask, { [name]: value });
  const verdict = oneOf(VERDICTS, one(query, "verdict"));
  const group = oneOf(GROUPS, one(query, "group"));
  if (verdict) ask.verdict = verdict;
  if (group) ask.group = group;
  return ask;
}

export function queryOf(ask: UsageAsk, shown: boolean): Record<string, string> {
  const query: Record<string, string> = {};
  for (const key of ["paper", "draft", "topic", "verdict", "q", "group"] as const) if (ask[key]) query[key] = ask[key];
  if (ask.limit !== DEFAULT_LIMIT) query.limit = String(ask.limit);
  if (shown) query.ask = "1";
  return query;
}

export function backTo(usage: string): RouteLocationRaw {
  const found = new URLSearchParams(usage);
  const query: Record<string, string> = {};
  for (const key of USAGE_KEYS) {
    const value = found.get(key);
    if (value !== null) query[key] = value;
  }
  return { path: "/corpus/usage", query };
}
