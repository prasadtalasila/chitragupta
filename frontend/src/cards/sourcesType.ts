import { provide } from "vue";

import SourceDetail from "./sources/SourceDetail.vue";
import SourceQuick from "./sources/SourceQuick.vue";
import SourcesHeader from "./sources/SourcesHeader.vue";
import SourceSummary from "./sources/SourceSummary.vue";
import { keyOf, SOURCES, SOURCES_NAME, sourcesContext, type SourceRow, type SourcesSource, type SourceState } from "./sources/context";
import type { CardType } from "./types";

// On the scale Style's levels share: an error 3, a warning 2, a suggestion 1.
const WORST: Record<SourceState, number> = { "no support": 2.8, check: 2.7, weak: 2.5, edited: 1.5, supported: 0.5, accepted: 0 };

const being = (state: SourceState) => (row: SourceRow) => row.state === state;

export function useSourcesType(source: SourcesSource): CardType<SourceRow> {
  const context = sourcesContext(source);
  provide(SOURCES, context);
  return {
    name: SOURCES_NAME,
    tracked: true,
    tone: "var(--primary)",
    views: ["edit", "read"],
    multi: true,
    filters: [
      { key: "all", label: "All", test: (row) => row.state !== "accepted" },
      { key: "weak", label: "Weak", test: being("weak") },
      { key: "no-support", label: "No support", test: being("no support") },
      { key: "check", label: "Check", test: being("check") },
      { key: "edited", label: "Edited", test: being("edited") },
      { key: "accepted", label: "Accepted", test: being("accepted") },
    ],
    rows: () => context.rows().map(({ card, state }) => ({ id: keyOf(card), line: card.line, worst: WORST[state], card, state })),
    active: () => context.checking || context.running || context.accepted !== null || context.payload?.provenance_report === "missing",
    attrs: (row) => ({ "data-source-card": row.id, "data-state": row.state, class: row.state === "edited" && "rounded border border-dashed px-1" }),
    header: SourcesHeader,
    summary: SourceSummary,
    quick: SourceQuick,
    detail: SourceDetail,
  };
}
