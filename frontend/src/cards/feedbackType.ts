import { provide } from "vue";

import type { CardType } from "./types";
import { FEEDBACK, FEEDBACK_NAME, feedbackContext, type FeedbackRow, type FeedbackSource } from "./feedback/context";
import FeedbackDetail from "./feedback/FeedbackDetail.vue";
import FeedbackMessages from "./feedback/FeedbackMessages.vue";
import FeedbackQuick from "./feedback/FeedbackQuick.vue";
import FeedbackSummary from "./feedback/FeedbackSummary.vue";

type Kind = FeedbackRow["comment"]["kind"];

// Asked for by the person, so above what the checks found on their own but for a style error.
const WORST: Record<Kind, number> = { rewrite: 2.9, question: 2.8, note: 2.75 };

const being = (kind: Kind) => (row: FeedbackRow) => row.comment.kind === kind;

export function useFeedbackType(source: FeedbackSource): CardType<FeedbackRow> {
  const context = feedbackContext(source);
  provide(FEEDBACK, context);
  const faint = (row: FeedbackRow) => row.comment.accepted || row.edited;
  return {
    name: FEEDBACK_NAME,
    tracked: true,
    tone: "var(--feedback-foreground)",
    views: ["edit"],
    multi: true,
    filters: [
      { key: "all", label: "All", test: () => true },
      { key: "question", label: "Queries", test: being("question") },
      { key: "note", label: "Notes", test: being("note") },
      { key: "rewrite", label: "Rewrites", test: being("rewrite") },
    ],
    rows: () => context.rows().map(({ comment, edited }) => ({ id: comment.id, line: comment.line, worst: WORST[comment.kind], comment, edited })),
    active: () => context.problem !== null,
    note: "Edit view only · asked for with Feedback… beside Save · not saved",
    attrs: (row) => ({ "data-feedback-card": row.id, "data-kind": row.comment.kind, "data-edited": row.edited || undefined, class: faint(row) && "opacity-60" }),
    messages: FeedbackMessages,
    summary: FeedbackSummary,
    quick: FeedbackQuick,
    detail: FeedbackDetail,
  };
}
