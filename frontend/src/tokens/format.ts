import type { ShowPayload, TokensRow } from "@/api/generated/draft/tokens/show";

// Display only: every count, sum and flag here is the payload's; the page formats them.
const UNITS: readonly [number, string][] = [
  [1e9, "B"],
  [1e6, "M"],
  [1e3, "k"],
];

export function compact(count: number): string {
  const unit = UNITS.find(([size]) => count >= size);
  if (!unit) return String(count);
  return `${(count / unit[0]).toPrecision(3)}${unit[1]}`;
}

export function full(count: number): string {
  return count.toLocaleString("en");
}

export function total(row: TokensRow, form: (count: number) => string): string {
  return `${row.lower_bound ? "≥ " : ""}${form(row.total)}`;
}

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
  return payload && recorded(payload) ? total(payload.summary, compact) : undefined;
}
