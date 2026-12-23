import { type InjectionKey, reactive, watch } from "vue";

import { type FollowSource, useFollowed } from "@/cards/follow";
import type { CardRow } from "@/cards/types";
import { useAgentStore } from "@/stores/agent";

import { type Comment, commentsOf, drop, keep, take } from "./held";

export { MOVED } from "@/cards/follow";

export const FEEDBACK_NAME = "Feedback";

export type FeedbackSource = FollowSource;

export interface FeedbackRow extends CardRow {
  comment: Comment;
  // Its rewrite is in the editor's text.
  accepted: boolean;
  edited: boolean;
}

export function feedbackContext(source: FeedbackSource) {
  const agent = useAgentStore();
  const { problem, missed, rows, place, accept } = useFollowed<Comment>(source, { name: FEEDBACK_NAME, many: "comments", of: commentsOf, keep, keyOf: (one) => one.id });

  // The length and not its truth: comments on another draft can be waiting there.
  watch(() => [source.enabled && source.reads, agent.feedback.length] as const, ([reads]) => reads && take(source.draft) && void place(), { immediate: true });
  watch(() => [source.enabled && source.reads, source.saves] as const, ([reads]) => reads && void place(), { immediate: true });

  return reactive({
    problem,
    missed,
    rows: (): Omit<FeedbackRow, "id" | "line" | "worst">[] => rows().map(({ held, ...is }) => ({ comment: held, ...is })),
    place,
    accept: (comment: Comment) => accept(comment, comment.id, comment.text, comment.run),
    editHere: (comment: Comment) => source.editor!.selectClaim(FEEDBACK_NAME, comment.id),
    // Discard all leaves a rewrite already in the text: its Save still has to name who wrote it.
    discard: (id: string | null) => drop(source.draft, id === null ? commentsOf(source.draft).filter((one) => !one.accepted).map((one) => one.id) : [id]),
  });
}

export type FeedbackContext = ReturnType<typeof feedbackContext>;
export const FEEDBACK: InjectionKey<FeedbackContext> = Symbol("feedback cards");
