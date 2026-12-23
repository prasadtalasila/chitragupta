import { reactive } from "vue";

import type { RewriteThread } from "@/api/generated/api/agent-rewrite-state";
import { forgetRewrites } from "@/api/rewrite";
import type { Followed } from "@/cards/follow";
import { useAgentStore } from "@/stores/agent";

import { useRewriteStore } from "./store";

type Rewritten = NonNullable<RewriteThread["reply"]>;

export const NO_SUPPORT = "No kept evidence supports this.";

// One request and its answer; neither a reply nor a reason while the agent writes. `kept`: papers sent and held.
export interface Round {
  asked: string;
  reply: Rewritten | null;
  why: string | null;
  kept: RewriteThread["kept"];
}

// `quote`: the whole sentences holding the words selected. `run`: who wrote the latest reply. `since`: the stream's
// number when its last request began. `ended`: the server no longer holds it.
export interface HeldThread extends Followed {
  draft: string;
  action: string;
  label: string;
  selected: string;
  rounds: Round[];
  state: "writing" | "ready" | "failed";
  run: RewriteThread["run"];
  since: number;
  ended: boolean;
}

// Each draft's threads, in this page's memory alone: closing an editor keeps them and a reload ends them.
const held = reactive(new Map<string, HeldThread[]>());
// Dropped here, so an event already on its way brings none back.
const gone = new Set<string>();

export function threadsOf(draft: string): HeldThread[] {
  return held.get(draft) ?? [];
}

// An instruction is given in full in the thread alone.
export const shortOf = (label: string) => (label.startsWith("Own instruction,") ? "Own instruction" : label);

const open = (round: Round | undefined) => round !== undefined && !round.reply && round.why === null;
export const unsupported = (thread: HeldThread) => thread.rounds.at(-1)!.why === NO_SUPPORT;

// The round whose reply can be accepted.
export function latestAt(thread: HeldThread): number {
  return unsupported(thread) ? -1 : thread.rounds.findLastIndex((round) => round.reply);
}

export function latest(thread: HeldThread): Rewritten | null {
  return thread.rounds[latestAt(thread)]?.reply ?? null;
}

// The words the row shows: once accepted those in the text, whatever came since.
export function wordsOf(thread: HeldThread): string | undefined {
  const { accepted, taken, rounds } = thread;
  return accepted ? rounds.find((round) => round.reply?.comment.id === taken!.id)!.reply!.words : latest(thread)?.words;
}

const same = (one: Round, other: Round) => one.asked === other.asked && one.why === other.why && one.reply?.comment.id === other.reply?.comment.id;

const STATES = { writing: "writing", done: "ready", failed: "failed" } as const;

// One event, or the server's answer about a thread, which can repeat what an event said or tell what one lost said.
export function hold(told: RewriteThread, since: number): void {
  if (gone.has(told.id)) return;
  const threads = threadsOf(told.draft);
  const before = threads.find((one) => one.id === told.id);
  const rounds = before?.rounds ?? [];
  const last = rounds.at(-1);
  const now: Round = { asked: told.asked, reply: told.reply, why: told.why, kept: told.kept };
  const { line, span, quote } = told.place;
  const thread: HeldThread = {
    id: told.id,
    draft: told.draft,
    action: told.action,
    label: told.label,
    selected: told.selected,
    line,
    span,
    quote,
    rounds: last && (open(last) || same(last, now)) ? [...rounds.slice(0, -1), now] : [...rounds, now],
    state: STATES[told.state],
    accepted: before?.accepted ?? false,
    taken: before?.taken ?? null,
    run: told.run ?? before?.run ?? null,
    since: before && (told.state !== "writing" || open(last)) ? before.since : since,
    ended: false,
  };
  held.set(told.draft, before ? threads.map((one) => (one.id === told.id ? thread : one)) : [...threads, thread]);
}

// The bar's requests whose thread the page holds or dropped, or the server no longer holds.
export function settle(ids: readonly string[]): void {
  const store = useRewriteStore();
  store.asked = store.asked.filter(({ id }) => !ids.includes(id));
}

// What the agent's stream brought for this draft, oldest first.
export function take(draft: string): RewriteThread[] {
  const agent = useAgentStore();
  const mine = agent.rewrites.filter((told) => told.draft === draft);
  if (!mine.length) return [];
  agent.rewrites = agent.rewrites.filter((told) => told.draft !== draft);
  for (const told of mine) hold(told, told.seq);
  settle(mine.map((told) => told.id));
  return mine.filter((told) => !gone.has(told.id));
}

// `first`: what has to end before the server forgets them.
export function drop(draft: string, ids: readonly string[], first: Promise<unknown> = Promise.resolve()): void {
  if (!ids.length) return;
  for (const id of ids) gone.add(id);
  held.set(draft, threadsOf(draft).filter((one) => !ids.includes(one.id)));
  settle(ids);
  const { tab } = useAgentStore();
  // One it still holds is let go with the tab's session.
  void first.then(() => forgetRewrites(tab, ids)).catch(() => undefined);
}

export function keep(draft: string, threads: HeldThread[]): void {
  drop(draft, threadsOf(draft).filter((one) => !threads.some((other) => other.id === one.id)).map((one) => one.id));
  held.set(draft, threads);
}

export function end(draft: string, ids: readonly string[]): void {
  for (const one of threadsOf(draft).filter(({ id }) => ids.includes(id))) Object.assign(one, { ended: true, state: one.state === "writing" ? "failed" : one.state });
}

// The reply's own id: a thread's is no comment's.
export function acceptedThreads(draft: string) {
  return threadsOf(draft).flatMap((one) => (one.accepted ? [{ thread: one.id, sent: { ...one.taken!, action: one.action, label: one.label } }] : []));
}

export function forgetAll(): void {
  held.clear();
  gone.clear();
}
