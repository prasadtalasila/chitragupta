import { provide } from "vue";

import type { FollowSource } from "./follow";
import type { CardType } from "./types";
import { REWRITE, REWRITE_NAME, rewriteContext, type RewriteRow } from "./rewrite/context";
import RewriteDetail from "./rewrite/RewriteDetail.vue";
import RewriteMessages from "./rewrite/RewriteMessages.vue";
import RewriteQuick from "./rewrite/RewriteQuick.vue";
import RewriteSummary from "./rewrite/RewriteSummary.vue";

// Just asked for by the person, so above everything but a style error.
const WORST = 2.95;

export function useRewriteType(source: FollowSource): CardType<RewriteRow> {
  const context = rewriteContext(source);
  provide(REWRITE, context);
  return {
    name: REWRITE_NAME,
    tracked: true,
    tone: "var(--rewrite-foreground)",
    views: ["edit"],
    filters: [{ key: "all", label: "All", test: () => true }],
    // Each on a card of its own, which opens by itself whatever is near.
    rows: () => context.rows().map((row) => ({ id: row.thread.id, line: row.thread.line, worst: WORST, group: row.thread.id, ...row })),
    active: () => context.problem !== null,
    note: "Edit view only · select text to ask · not saved",
    // By colour and not opacity, which would take the small text below a readable contrast.
    attrs: (row) => ({ "data-rewrite-card": row.id, "data-edited": row.edited || undefined, class: (row.accepted || row.edited) && "text-muted-foreground" }),
    messages: RewriteMessages,
    summary: RewriteSummary,
    quick: RewriteQuick,
    detail: RewriteDetail,
  };
}
