import { provide } from "vue";

import type { CardType } from "./types";
import { keyOf, UNCITED, UNCITED_NAME, uncitedContext, type UncitedRow, type UncitedSource, type UncitedState } from "./uncited/context";
import UncitedDetail from "./uncited/UncitedDetail.vue";
import UncitedHeader from "./uncited/UncitedHeader.vue";
import UncitedQuick from "./uncited/UncitedQuick.vue";
import UncitedSummary from "./uncited/UncitedSummary.vue";

// Below Sources' weak 2.5: a sentence with no citation is a question, not a broken one.
const WORST: Record<UncitedState, number> = { bare: 2.4, "in-block": 1.6, accepted: 0 };

const being = (state: UncitedState) => (row: UncitedRow) => row.state === state;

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
      { key: "in-block", label: "In a citing block", test: being("in-block") },
      { key: "accepted", label: "Accepted", test: being("accepted") },
    ],
    rows: () => context.rows().map(({ card, edited }) => ({ id: keyOf(card), line: card.line, worst: WORST[card.state], card, state: card.state, edited })),
    active: () => context.refiling || context.accepted !== null || context.problem !== null || Boolean(context.payload?.note),
    none: () => Boolean(context.payload?.note),
    attrs: (row) => ({ "data-uncited-card": row.id, "data-state": row.state, "data-edited": row.edited || undefined, class: row.edited && "rounded border border-dashed px-1" }),
    header: UncitedHeader,
    summary: UncitedSummary,
    quick: UncitedQuick,
    detail: UncitedDetail,
  };
}
