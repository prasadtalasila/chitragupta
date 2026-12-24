import { provide } from "vue";

import { SKELETON, SKELETON_NAME, skeletonContext, type SkeletonRow, type SkeletonSource } from "./skeleton/context";
import SkeletonDetail from "./skeleton/SkeletonDetail.vue";
import SkeletonMessages from "./skeleton/SkeletonMessages.vue";
import SkeletonQuick from "./skeleton/SkeletonQuick.vue";
import SkeletonSummary from "./skeleton/SkeletonSummary.vue";
import type { CardType } from "./types";

export function useSkeletonType(source: SkeletonSource): CardType<SkeletonRow> {
  const context = skeletonContext(source);
  provide(SKELETON, context);
  return {
    name: SKELETON_NAME,
    tracked: true,
    tone: "var(--skeleton-foreground)",
    views: ["edit"],
    filters: [{ key: "all", label: "To settle", test: () => true }],
    rows: () => context.rows(),
    active: () => context.own.problem !== null || context.own.note !== null || context.own.dropping !== null,
    note: "Edit view only · read again from the saved files after each save",
    attrs: (row) => ({ "data-skeleton-card": row.id, "data-kind": row.item.kind, "data-edited": row.edited || undefined, class: row.edited && "opacity-60" }),
    messages: SkeletonMessages,
    summary: SkeletonSummary,
    quick: SkeletonQuick,
    detail: SkeletonDetail,
  };
}
