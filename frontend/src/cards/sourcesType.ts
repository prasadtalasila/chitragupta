import { provide } from "vue";

import SourceDetail from "./sources/SourceDetail.vue";
import SourceQuick from "./sources/SourceQuick.vue";
import { shortAge } from "./sources/labels";
import SourcesMessages from "./sources/SourcesMessages.vue";
import SourcesReport from "./sources/SourcesReport.vue";
import SourceSummary from "./sources/SourceSummary.vue";
import { keyOf, SOURCES, SOURCES_NAME, type SourcesContext, sourcesContext, type SourceRow, type SourcesSource, type SourceState } from "./sources/context";
import type { CardType, Status } from "./types";

// On the scale Style's levels share: an error 3, a warning 2, a suggestion 1.
const WORST: Record<SourceState, number> = { "no support": 2.8, check: 2.7, weak: 2.5, edited: 1.5, unchecked: 1.4, supported: 0.5, accepted: 0 };

const being = (state: SourceState) => (row: SourceRow) => row.state === state;

function statusOf(context: SourcesContext): Status | null {
  const payload = context.payload;
  if (context.running) return { text: "Support running…", state: "busy" };
  if (!payload || payload.provenance_report === "missing") return context.checking ? { text: "Support checking…", state: "busy" } : null;
  if (payload.support_modified === null) return { text: "Support none", state: "none" };
  if (payload.changed_since_support) return { text: `Support: ${payload.changed_since_support} changed`, state: "stale" };
  return { text: `Support ${shortAge(payload.support_modified, Date.now())}`, state: "ok" };
}

// `sources`: what the cards are drawn from, for the view's citekeys: a component cannot inject what it provides.
export function useSourcesType(source: SourcesSource): { type: CardType<SourceRow>; sources: SourcesContext } {
  const context = sourcesContext(source);
  provide(SOURCES, context);
  const type: CardType<SourceRow> = {
    name: SOURCES_NAME,
    tracked: true,
    tone: "var(--primary)",
    views: ["edit", "read"],
    multi: true,
    filters: [
      { key: "all", label: "All", test: (row) => row.state !== "accepted" },
      { key: "weak", label: "Weak", test: being("weak") },
      { key: "no-support", label: "Absent", test: being("no support") },
      { key: "check", label: "Check", test: being("check") },
      { key: "edited", label: "Edited", test: being("edited"), settled: true },
      { key: "accepted", label: "Done", test: being("accepted") },
    ],
    rows: () => context.rows().map(({ card, state, settled }) => ({ id: keyOf(card), line: card.line, worst: WORST[state], card, state, settled, hide: card.state === "accepted" ? undefined : card.id })),
    active: () => context.checking || context.running || context.accepted !== null || context.payload?.provenance_report === "missing",
    attrs: (row) => ({ "data-source-card": row.id, "data-state": row.state, class: row.state === "edited" && "rounded border border-dashed px-1" }),
    status: () => statusOf(context),
    report: SourcesReport,
    messages: SourcesMessages,
    summary: SourceSummary,
    quick: SourceQuick,
    detail: SourceDetail,
  };
  return { type, sources: context };
}
