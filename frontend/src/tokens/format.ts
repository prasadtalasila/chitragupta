import type { ShowPayload, TokensRow } from "@/api/generated/draft/tokens/show";

// Display only: every count, sum and flag here is the payload's; the page formats them.
const UNITS: readonly [number, string][] = [
  [1e9, "B"],
  [1e6, "M"],
  [1e3, "k"],
];

// The unit is picked after rounding, so 999,999 is 1.00M and never 1.00e+3k.
export function compact(count: number): string {
  const unit = UNITS.find(([size]) => Number((count / size).toPrecision(3)) >= 1);
  if (!unit) return String(count);
  const scaled = count / unit[0];
  return `${Number(scaled.toPrecision(3)) >= 1000 ? Math.round(scaled) : scaled.toPrecision(3)}${unit[1]}`;
}

export function full(count: number): string {
  return count.toLocaleString("en");
}

export function total(row: TokensRow, form: (count: number) => string, starred = true): string {
  const marks = `${row.includes_earlier ? " *" : ""}${row.subagents_unknown ? " †" : ""}`;
  return `${row.lower_bound ? "≥ " : ""}${form(row.total)}${starred ? marks : ""}`;
}

export const INCLUDES_EARLIER = "* includes what the same session did before the run started: no start line bounds it.";
export const SUBAGENTS_UNKNOWN = "† marked from a Codex session whose subagent threads were not counted: what they spent may be missing.";

export function share(row: TokensRow): string | null {
  if (!row.total) return null;
  const percent = Math.round((row.output / row.total) * 100);
  return percent === 0 && row.output ? "<1%" : `${percent}%`;
}

const HARNESSES: Readonly<Record<string, string>> = { "claude-code": "Claude Code", codex: "Codex", opencode: "OpenCode" };

export function harnessName(harness: string | null): string {
  return harness === null ? "" : (HARNESSES[harness] ?? harness);
}

export function ended(stamp: string | null): string {
  return stamp === null ? "" : stamp.slice(0, 16).replace("T", " ");
}

export function plural(count: number, one: string, many: string): string {
  return `${count} ${count === 1 ? one : many}`;
}

export function recorded(payload: ShowPayload): boolean {
  return payload.lines > 0 && (payload.rows.length > 0 || payload.unattributed !== null);
}

export function menuTotal(payload: ShowPayload | null | undefined): string | undefined {
  return payload && recorded(payload) ? total(payload.summary, compact, false) : undefined;
}
