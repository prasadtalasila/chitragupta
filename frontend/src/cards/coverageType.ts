import { provide } from "vue";

import CoverageDetail from "./coverage/CoverageDetail.vue";
import CoverageHeader from "./coverage/CoverageHeader.vue";
import CoverageQuick from "./coverage/CoverageQuick.vue";
import CoverageSummary from "./coverage/CoverageSummary.vue";
import { COVERAGE, coverageContext, type CoverageCardRow, type CoverageSource } from "./coverage/context";
import type { CardType } from "./types";

export function useCoverageType(source: CoverageSource): CardType<CoverageCardRow> {
  const context = coverageContext(source);
  provide(COVERAGE, context);
  return {
    name: "Coverage",
    tone: "oklch(0.55 0.11 165)",
    views: ["edit", "read"],
    filters: [
      { key: "to-judge", label: "To judge", test: (row) => row.kind !== "rejected" },
      { key: "rejected", label: "Rejected", test: (row) => row.kind === "rejected" },
    ],
    rows: context.rows,
    active: () => Boolean(context.payload) || context.problem !== null,
    attrs: (row) => ({ "data-coverage-card": row.id, "data-kind": row.kind }),
    header: CoverageHeader,
    summary: CoverageSummary,
    quick: CoverageQuick,
    detail: CoverageDetail,
  };
}
