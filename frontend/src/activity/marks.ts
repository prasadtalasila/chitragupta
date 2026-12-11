import type { ActivityRow } from "@/api/generated/review/activity";

export const STALE = "rounded-full border border-amber-500 px-2 py-0.5 text-xs text-amber-700 dark:text-amber-300";
export const CURRENT = "bg-kept text-kept-foreground rounded-full px-2 py-0.5 text-xs";
export const FAILING = "bg-rejected text-rejected-foreground rounded-full px-2 py-0.5 text-xs";
export const PLAIN = "bg-muted text-muted-foreground rounded-full px-2 py-0.5 text-xs";

export function gateLabel(row: ActivityRow): string {
  if (row.gate === "pass") return "gate pass";
  if (row.gate === "fail") return `gate fail · ${row.gate_failures}`;
  return row.gate_problem ?? "gate not run";
}

export function agendaLabel(row: ActivityRow): string | null {
  if (row.open_items === null) return null;
  return `agenda ${row.open_items} open${row.agenda_stale ? " · stale" : ""}`;
}

export function changeSource(row: ActivityRow): string {
  return row.last_change.source === "file" ? "file date" : "revisions.md";
}
