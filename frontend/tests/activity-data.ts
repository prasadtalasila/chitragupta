import type { ActivityRow, ReviewActivityPayload } from "@/api/generated/review/activity";

const REPORT = { md: "content/review/dt/survey.support.md", json: null, read: null, answers: null };

export function row(over: Partial<ActivityRow> = {}): ActivityRow {
  return {
    draft: "content/drafts/dt/survey.md",
    dossier: "dt/survey",
    title: "A survey",
    genre: "survey",
    last_change: { date: "2026-12-03", source: "revisions" },
    step: "check",
    step_label: "Check",
    step_reason: null,
    gate: "pass",
    gate_failures: 0,
    gate_problem: null,
    open_items: 3,
    agenda_stale: true,
    reports: [
      { kind: "support", ...REPORT, modified: "2026-12-04T10:00:00Z", stale: false },
      { kind: "verbatim", ...REPORT, modified: "2026-11-28T10:00:00Z", stale: true },
    ],
    stale_reports: 1,
    ...over,
  };
}

export const FAILING = row({
  dossier: "sim/digest",
  genre: null,
  last_change: { date: "2026-11-26", source: "file" },
  step: null,
  step_label: null,
  step_reason: "scope.md records no genre",
  gate: "fail",
  gate_failures: 8,
  open_items: null,
  agenda_stale: false,
  reports: [],
  stale_reports: 0,
});

export function payload(rows: ActivityRow[], notes: string[] = []): ReviewActivityPayload {
  return {
    verb: "review activity",
    command: "python -m chitragupta.review activity",
    version: "9.13.0",
    view: "activity",
    filters: { since: null, draft: null, stale: false },
    total: 23,
    truncated: true,
    summary: { shown: rows.length, with_stale: 4, gate_failing: 1 },
    rows,
    notes,
  };
}

