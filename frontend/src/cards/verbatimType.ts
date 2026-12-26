import { provide } from "vue";

import type { VerbatimCard } from "@/api/generated/review/verbatim-cards";

import type { CardType } from "./types";
import { keyOf, VERBATIM, VERBATIM_NAME, verbatimContext, type VerbatimRow, type VerbatimSource } from "./verbatim/context";
import { statusOf } from "./verbatim/status";
import VerbatimDetail from "./verbatim/VerbatimDetail.vue";
import VerbatimMessages from "./verbatim/VerbatimMessages.vue";
import VerbatimQuick from "./verbatim/VerbatimQuick.vue";
import VerbatimReport from "./verbatim/VerbatimReport.vue";
import VerbatimSummary from "./verbatim/VerbatimSummary.vue";

// Copied words outrank a sentence with no citation (2.4) and a restatement does not; Sources' `check` is 2.7.
const WORST: Record<VerbatimCard["kind"], number> = { copied: 2.6, "near copy": 2.55, restated: 2.3 };

const being = (state: VerbatimCard["state"]) => (row: VerbatimRow) => row.card.state === state;

export function useVerbatimType(source: VerbatimSource): CardType<VerbatimRow> {
  const context = verbatimContext(source);
  provide(VERBATIM, context);
  const none = () => Boolean(context.payload?.note);
  return {
    name: VERBATIM_NAME,
    tracked: true,
    tone: "var(--verbatim-foreground)",
    views: ["edit", "read"],
    multi: true,
    additive: true,
    filters: [
      { key: "open", label: "Open", test: being("open") },
      { key: "cited", label: "Cited", test: being("cited") },
      { key: "accepted", label: "Done", test: being("accepted") },
    ],
    rows: () => context.rows().map(({ card, edited, settled }) => ({ id: keyOf(card), line: card.line, worst: card.state === "accepted" ? 0 : WORST[card.kind], card, edited, settled, hide: card.state === "accepted" ? undefined : card.id })),
    // Its report offers the only run that finds restatements, so it is in reach with no card to show.
    active: () => source.enabled,
    none,
    attrs: (row) => ({ "data-verbatim-card": row.id, "data-state": row.card.state, "data-edited": row.edited || undefined, class: row.edited && "rounded border border-dashed px-1" }),
    status: () => statusOf(context),
    report: VerbatimReport,
    messages: VerbatimMessages,
    summary: VerbatimSummary,
    quick: VerbatimQuick,
    detail: VerbatimDetail,
  };
}
