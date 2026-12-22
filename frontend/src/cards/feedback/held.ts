import { reactive } from "vue";

import type { FeedbackEvent } from "@/api/generated/webapp/agent-event";
import { useAgentStore } from "@/stores/agent";

type Told = FeedbackEvent["comments"][number];

// `accepted`: its rewrite is in the editor's text and not on disk yet.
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
  keep(draft, comments.slice(-MOST));
  return true;
}

// An accepted rewrite stays until its Save, which names the run that wrote it.
export function discard(draft: string, id: string | null): void {
  keep(draft, commentsOf(draft).filter((one) => one.accepted || (id !== null && one.id !== id)));
}

export function acceptedOf(draft: string) {
  return commentsOf(draft)
    .filter((one) => one.accepted)
    .map(({ id, quote, text, run }) => ({ id, quote, text, run }));
}

export function forgetAll(): void {
  held.clear();
}
