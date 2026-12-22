import { type InjectionKey, reactive, shallowRef, toRefs, watch } from "vue";

import { placeFeedback } from "@/api/feedback";
import { writeProblem } from "@/api/problems";
import type { SourcesSource } from "@/cards/sources/shared";
import type { CardRow } from "@/cards/types";
import { useAgentStore } from "@/stores/agent";

import { type Comment, commentsOf, discard, keep, take } from "./held";

export const FEEDBACK_NAME = "Feedback";
export const MOVED = "The sentence no longer reads as it did; nothing was changed.";

export interface FeedbackSource extends Pick<SourcesSource, "draft" | "editor" | "revision" | "saves" | "reads" | "enabled" | "expect"> {
  // The editor holds text that is not on disk.
  dirty: boolean;
}

export interface FeedbackRow extends CardRow {
  comment: Comment;
  edited: boolean;
}

export function feedbackContext(source: FeedbackSource) {
  const agent = useAgentStore();
  // The comments this editor knows the place of: none is drawn before the server has said where it is.
  const placed = shallowRef(new Set<string>());
  const own = reactive({ problem: null as string | null, missed: null as string | null });
  let asked = 0;

  const edited = (one: Comment) => source.editor!.unsaved(FEEDBACK_NAME, one.id) || source.editor!.saved(FEEDBACK_NAME, one.id);
  function rows(): { comment: Comment; edited: boolean }[] {
    void source.revision;
    if (!source.editor || !source.enabled) return [];
    return commentsOf(source.draft)
      .filter((one) => placed.value.has(one.id))
      .map((comment) => ({ comment, edited: edited(comment) }));
  }

  // The file on disk is what the server reads. One it no longer holds is gone, unless the editor shows an older text:
  // then each stays at its line as edited until the editor reads the file again.
  async function place(): Promise<void> {
    const mine = ++asked;
    const before = commentsOf(source.draft);
    if (!before.length) return;
    own.problem = null;
    try {
      const found = await placeFeedback(source.draft, Object.fromEntries(before.map((one) => [one.id, one.quote])));
      if (mine !== asked) return;
      const same = found.fingerprint === source.expect;
      const places = new Map(found.places.map((one) => [one.id, one]));
      const comments = commentsOf(source.draft)
        .filter((one) => !same || places.has(one.id))
        // Clean text holds no accepted rewrite the disk lacks: one still open was undone.
        .map((one) => ({ ...one, ...(same ? places.get(one.id) : {}), accepted: one.accepted && (!same || source.dirty) }));
      keep(source.draft, comments);
      source.editor!.track(FEEDBACK_NAME, comments.map(({ id, line, span }) => ({ id, line, span: same ? span : null })));
      placed.value = new Set(comments.map((one) => one.id));
    } catch (error) {
      if (mine === asked) own.problem = `The comments could not be placed: ${writeProblem(error)}`;
    }
  }

  function accept(comment: Comment): void {
    const landed = source.editor!.replaceClaim!(FEEDBACK_NAME, comment.id, comment.quote, comment.text);
    own.missed = landed ? null : comment.id;
    if (landed) comment.accepted = true;
  }

  // The length and not its truth: comments on another draft can be waiting there.
  watch(() => [source.enabled && source.reads, agent.feedback.length] as const, ([reads]) => reads && take(source.draft) && void place(), { immediate: true });
  watch(() => [source.enabled && source.reads, source.saves] as const, ([reads]) => reads && void place(), { immediate: true });

  return reactive({
    ...toRefs(own),
    rows,
    place,
    accept,
    editHere: (comment: Comment) => source.editor!.selectClaim(FEEDBACK_NAME, comment.id),
    discard: (id: string | null) => discard(source.draft, id),
  });
}

export type FeedbackContext = ReturnType<typeof feedbackContext>;
export const FEEDBACK: InjectionKey<FeedbackContext> = Symbol("feedback cards");
