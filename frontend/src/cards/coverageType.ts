import { provide } from "vue";

import CoverageDetail from "./coverage/CoverageDetail.vue";
import CoverageMessages from "./coverage/CoverageMessages.vue";
import CoverageQuick from "./coverage/CoverageQuick.vue";
import CoverageReport from "./coverage/CoverageReport.vue";
import CoverageSummary from "./coverage/CoverageSummary.vue";
import { COVERAGE, coverageContext, type CoverageCardRow, type CoverageSource } from "./coverage/context";
import type { CardType, Status } from "./types";

const STATUS: Record<"missing" | "stale" | "current", Status> = {
  missing: { text: "Coverage none", state: "none" },
  stale: { text: "Coverage stale", state: "stale" },
  current: { text: "Coverage current", state: "ok" },
};

function statusOf(context: ReturnType<typeof coverageContext>): Status | null {
  const payload = context.payload;
  if (context.running || payload?.coverage_running) return { text: "Coverage running…", state: "busy" };
  return payload?.recorded_queries ? STATUS[payload.report] : null;
}

export function useCoverageType(source: CoverageSource): CardType<CoverageCardRow> {
  const context = coverageContext(source);
  provide(COVERAGE, context);
  return {
    name: "Coverage",
    tone: "light-dark(oklch(0.5 0.11 165), oklch(0.82 0.08 165))",
    views: ["edit", "read"],
    filters: [
      { key: "to-judge", label: "Open", test: (row) => row.kind !== "rejected" },
      { key: "rejected", label: "Done", test: (row) => row.kind === "rejected" },
    ],
    rows: context.rows,
    active: () => Boolean(context.payload) || context.problem !== null,
    attrs: (row) => ({ "data-coverage-card": row.id, "data-kind": row.kind }),
    status: () => statusOf(context),
    report: CoverageReport,
    messages: CoverageMessages,
    summary: CoverageSummary,
    quick: CoverageQuick,
    detail: CoverageDetail,
  };
}
