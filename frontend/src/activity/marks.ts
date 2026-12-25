import type { ActivityRow, ReviewActivityPayload } from "@/api/generated/review/activity";

export const STALE = "rounded-full border border-amber-500 px-2 py-0.5 text-xs text-amber-700 dark:text-amber-300";
export const CURRENT = "bg-kept text-kept-foreground rounded-full px-2 py-0.5 text-xs";
export const FAILING = "bg-rejected text-rejected-foreground rounded-full px-2 py-0.5 text-xs";
export const PLAIN = "bg-muted rounded-full px-2 py-0.5 text-xs";
// A pill in a table cell keeps to one line; the table scrolls instead.
export const ONE_LINE = "whitespace-nowrap";

export function gateLabel(row: ActivityRow): string {
  if (row.gate === "pass") return "citations pass";
  if (row.gate === "fail") return `citations fail · ${row.gate_failures}`;
  return row.gate_problem ?? "citations not checked";
}

export function agendaLabel(row: ActivityRow): string | null {
  if (row.open_items === null) return null;
  return `agenda ${row.open_items} open${row.agenda_stale ? " · stale" : ""}`;
}

export function changeSource(row: ActivityRow): string {
  return row.last_change.source === "file" ? "file date" : "revisions.md";
}

export function summaryLine(found: ReviewActivityPayload): string {
  const shown = `${found.summary.shown} of ${found.total} drafts`;
  return `${shown} · ${found.summary.with_stale} with stale reviews · ${found.summary.gate_failing} failing the citation check`;
}
