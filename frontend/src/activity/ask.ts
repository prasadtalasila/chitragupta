import type { LocationQuery } from "vue-router";

export interface ActivityAsk {
  since?: string;
  draft?: string;
  stale: boolean;
  limit: number;
}

export const DEFAULT_LIMIT = 50;
const DAY = /^\d{4}-\d{2}-\d{2}$/;

function one(query: LocationQuery, key: string): string | undefined {
  const raw = query[key];
  const value = Array.isArray(raw) ? raw[0] : raw;
  return value ? value : undefined;
}

export function askOf(query: LocationQuery): ActivityAsk {
  const limit = Number(one(query, "limit"));
  const ask: ActivityAsk = { stale: one(query, "stale") === "true", limit: Number.isInteger(limit) && limit > 0 ? limit : DEFAULT_LIMIT };
  const since = one(query, "since");
  const draft = one(query, "draft");
  if (since && DAY.test(since)) ask.since = since;
  if (draft) ask.draft = draft;
  return ask;
}

export function queryOf(ask: ActivityAsk): Record<string, string> {
  const query: Record<string, string> = {};
  if (ask.since) query.since = ask.since;
  if (ask.draft) query.draft = ask.draft;
  if (ask.stale) query.stale = "true";
  if (ask.limit !== DEFAULT_LIMIT) query.limit = String(ask.limit);
  return query;
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

// "2026-12-03" as "3 Dec", without the browser's clock or locale.
export function dayLabel(day: string | null): string {
  if (day === null) return "no date";
  const [, month, date] = day.split("-");
  return `${Number(date)} ${MONTHS[Number(month) - 1]}`;
}

// An ISO 8601 UTC time's day in the viewer's time zone, as `dayLabel` shows it.
export function dayOf(iso: string | null): string {
  if (iso === null) return "no date";
  const when = new Date(iso);
  return `${when.getDate()} ${MONTHS[when.getMonth()]}`;
}
