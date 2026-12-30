import { provide } from "vue";

import { keyOf, READER, READER_NAME, readerContext, type ReaderRow, type ReaderSource } from "./reader/context";
import ReaderDetail from "./reader/ReaderDetail.vue";
import ReaderMessages from "./reader/ReaderMessages.vue";
import ReaderQuick from "./reader/ReaderQuick.vue";
import ReaderReport from "./reader/ReaderReport.vue";
import ReaderSummary from "./reader/ReaderSummary.vue";
import { statusOf } from "./reader/status";
import type { CardType } from "./types";

// A wrong value comes just before copied words (2.6), wording just after a restatement (2.3).
const WORST: Record<ReaderRow["finding"]["kind"], number> = { correction: 2.65, wording: 2.2 };

const open = ({ state }: Pick<ReaderRow, "state">) => state === "open";
const being = (kind: ReaderRow["finding"]["kind"]) => (row: ReaderRow) => open(row) && row.finding.kind === kind;

export function useReaderType(source: ReaderSource): CardType<ReaderRow> {
  const context = readerContext(source);
  provide(READER, context);
  return {
    name: READER_NAME,
    tracked: true,
    tone: "var(--reader-foreground)",
    views: ["edit", "read"],
    multi: true,
    filters: [
      { key: "all", label: "All", test: open },
      { key: "wording", label: "Wording", test: being("wording") },
      // A chip holds ten characters with its count, which "Corrections" alone passes.
      { key: "correction", label: "Errors", test: being("correction") },
      { key: "settled", label: "Settled", test: (row) => !open(row), settled: true },
    ],
    rows: () => context.rows().map((row) => ({ id: keyOf(row.finding), line: row.finding.line, worst: open(row) ? WORST[row.finding.kind] : 0, hide: open(row) ? row.finding.id : undefined, ...row })),
    active: () => context.payload !== null || context.unread !== null || context.left.length > 0,
    unused: () => context.payload === null && context.unread === null,
    attrs: (row) => ({ "data-reader-card": row.id, "data-kind": row.finding.kind, "data-state": row.state, "data-edited": row.edited || undefined, class: row.edited && "rounded border border-dashed px-1" }),
    status: () => statusOf(context),
    report: ReaderReport,
    messages: ReaderMessages,
    summary: ReaderSummary,
    quick: ReaderQuick,
    detail: ReaderDetail,
  };
}
