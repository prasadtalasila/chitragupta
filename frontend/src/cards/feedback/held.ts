import { reactive } from "vue";

import type { FeedbackEvent } from "@/api/generated/webapp/agent-event";
import { useAgentStore } from "@/stores/agent";

type Told = FeedbackEvent["comments"][number];

// `accepted`: its rewrite was put in the editor's text, and no Save has taken it. Undo may have taken it out again.
export interface Comment extends Told {
  run: FeedbackEvent["run"];
  accepted: boolean;
}

// As many as the server places in one request.
const MOST = 200;

// Each draft's comments, in this page's memory alone: closing an editor keeps them and a reload ends them.
const held = reactive(new Map<string, Comment[]>());

export function commentsOf(draft: string): Comment[] {
  return held.get(draft) ?? [];
}

export function keep(draft: string, comments: Comment[]): void {
  held.set(draft, comments);
}

// What the agent's stream brought for this draft; one already held is not added twice.
export function take(draft: string): boolean {
  const agent = useAgentStore();
  const mine = agent.feedback.filter((told) => told.draft === draft);
  if (!mine.length) return false;
  agent.feedback = agent.feedback.filter((told) => told.draft !== draft);
  const comments = [...commentsOf(draft)];
  for (const { comments: told, run } of mine) {
    for (const one of told) if (!comments.some((other) => other.id === one.id)) comments.push({ ...one, run, accepted: false });
  }
  // One accepted is never crowded out: its Save still has to name who wrote it.
  const accepted = comments.filter((one) => one.accepted);
  keep(draft, [...accepted, ...comments.filter((one) => !one.accepted).slice(accepted.length - MOST)]);
  return true;
}

export function drop(draft: string, ids: readonly string[]): void {
  keep(draft, commentsOf(draft).filter((one) => !ids.includes(one.id)));
}

// `reads`: whether a comment's sentence is what it was when the agent quoted it, as it is again after an Undo.
export function inText(one: Comment, reads: (id: string, quote: string) => boolean): boolean {
  return one.accepted && !reads(one.id, one.quote);
}

export function acceptedOf(draft: string, reads: (id: string, quote: string) => boolean) {
  return commentsOf(draft)
    .filter((one) => inText(one, reads))
    .map(({ id, quote, text, run }) => ({ id, quote, text, run }));
}

export function forgetAll(): void {
  held.clear();
}
