import { provide } from "vue";

import type { CardType, Status } from "./types";
import { keyOf, UNCITED, UNCITED_NAME, uncitedContext, type UncitedRow, type UncitedSource, type UncitedState } from "./uncited/context";
import UncitedDetail from "./uncited/UncitedDetail.vue";
import UncitedMessages from "./uncited/UncitedMessages.vue";
import UncitedQuick from "./uncited/UncitedQuick.vue";
import UncitedReport from "./uncited/UncitedReport.vue";
import UncitedSummary from "./uncited/UncitedSummary.vue";

// Below Sources' weak 2.5: a sentence with no citation is a question, not a broken one.
const WORST: Record<UncitedState, number> = { bare: 2.4, "in-block": 1.6, accepted: 0 };

const being = (state: UncitedState) => (row: UncitedRow) => row.state === state;

const STATUS: Record<"missing" | "stale" | "current", Status> = {
  missing: { text: "Uncited none yet", state: "none" },
  stale: { text: "Uncited stale", state: "stale" },
  current: { text: "Uncited current", state: "ok" },
};

function statusOf(context: ReturnType<typeof uncitedContext>): Status | null {
  const payload = context.payload;
  if (!payload || payload.note) return null;
  return context.refiling || payload.refile_running ? { text: "Uncited checking…", state: "busy" } : STATUS[payload.report];
}

export function useUncitedType(source: UncitedSource): CardType<UncitedRow> {
  const context = uncitedContext(source);
  provide(UNCITED, context);
  return {
    name: UNCITED_NAME,
    tracked: true,
    tone: "var(--uncited-foreground)",
    views: ["edit", "read"],
    multi: true,
    additive: true,
    filters: [
      { key: "bare", label: "Bare", test: being("bare") },
      { key: "in-block", label: "Nearby", test: being("in-block") },
      { key: "accepted", label: "Done", test: being("accepted") },
    ],
    rows: () => context.rows().map(({ card, edited, settled }) => ({ id: keyOf(card), line: card.line, worst: WORST[card.state], card, state: card.state, edited, settled, hide: card.state === "accepted" ? undefined : card.id })),
    active: () => context.refiling || context.accepted !== null || context.problem !== null || Boolean(context.payload?.note),
    none: () => Boolean(context.payload?.note),
    attrs: (row) => ({ "data-uncited-card": row.id, "data-state": row.state, "data-edited": row.edited || undefined, class: row.edited && "rounded border border-dashed px-1" }),
    status: () => statusOf(context),
    report: UncitedReport,
    messages: UncitedMessages,
    summary: UncitedSummary,
    quick: UncitedQuick,
    detail: UncitedDetail,
  };
}
