import { type InjectionKey, nextTick, reactive, ref, watch } from "vue";

import { noticeOf } from "@/agent/problems";
import { askedOnceMore, notReady, showAgent } from "@/agent/ready";
import { Refusal } from "@/api/client";
import type { RewriteThread } from "@/api/generated/api/agent-rewrite-state";
import { refineRewrite, rewriteState } from "@/api/rewrite";
import { useFindSource } from "@/cards/findSource";
import { type FollowSource, useFollowed } from "@/cards/follow";
import type { CardRow } from "@/cards/types";
import { useAgentStore } from "@/stores/agent";
import { useConnectionStore } from "@/stores/connection";
import { useShellStore } from "@/stores/shell";

import { drop, end, type HeldThread, hold, keep, latest, shortOf, take, threadsOf } from "./held";
import { useRewriteStore } from "./store";

export const REWRITE_NAME = "Rewrite";
export const ENDED = "The webapp no longer holds that rewrite. Select the words again.";
const SAVE_FIRST = "Save first: the agent reads the saved file";
// The server holds no more threads, and takes no more ids.
const MOST = 50;
// The core's own limit on what a search takes (`_uncited_cards.MAX_QUERY`), in characters.
const LONGEST = 512;

export interface RewriteRow extends CardRow {
  thread: HeldThread;
  // Its reply is in the editor's text.
  accepted: boolean;
  edited: boolean;
}

function saidOf({ state, label, reply, why }: RewriteThread): string {
  if (state === "writing") return `${shortOf(label)}: the agent is writing. The card is beside the text.`;
  return reply ? `Suggested: ${reply.words}` : `No rewrite: ${why}`;
}

const writing = (thread: HeldThread) => thread.state === "writing";

export function rewriteContext(source: FollowSource) {
  const agent = useAgentStore();
  const connection = useConnectionStore();
  const shell = useShellStore();
  const store = useRewriteStore();
  const { problem, missed, rows, place, accept } = useFollowed<HeldThread>(source, { name: REWRITE_NAME, many: "rewrites", of: threadsOf, keep, keyOf: (one) => one.id.slice(0, 8) });
  const finder = useFindSource(() => source.draft.endsWith(".tex"));
  // By thread: what is typed in its box, kept while its row is folded, and why its last request was refused.
  const typed = ref<Record<string, string>>({});
  const refused = ref<Record<string, string | null>>({});

  // Emptied first, so the same words are said twice.
  async function say(words: string): Promise<void> {
    shell.said = "";
    await nextTick();
    shell.said = words;
  }

  function arrived(told: RewriteThread[]): void {
    if (!told.length) return;
    void say(saidOf(told.at(-1)!));
    void place();
  }

  // An event a dropped stream lost is not sent again. What the stream said meanwhile is newer than this answer.
  async function catchUp(): Promise<void> {
    const before = threadsOf(source.draft);
    const ids = [...before.map((one) => one.id), ...store.asked.filter((one) => one.draft === source.draft).map((one) => one.id)];
    if (!ids.length) return;
    const told = await rewriteState(agent.tab, ids.slice(-MOST)).catch(() => null);
    if (!told) return;
    const unmoved = (id: string) => threadsOf(source.draft).find((one) => one.id === id)?.rounds === before.find((one) => one.id === id)?.rounds;
    const news = told.filter((one) => unmoved(one.id));
    for (const one of news) hold(one, agent.lastSeq);
    end(source.draft, ids.filter((id) => unmoved(id) && !told.some((one) => one.id === id)));
    const missed = news.findLast((one) => one.state !== "writing" && before.some((held) => held.id === one.id && writing(held)));
    if (missed) void say(saidOf(missed));
    if (news.length) void place();
  }

  watch(() => [source.enabled && source.reads, agent.rewrites.length] as const, ([reads]) => reads && arrived(take(source.draft)), { immediate: true });
  watch(() => [source.enabled && source.reads, source.saves] as const, ([reads]) => reads && void place(), { immediate: true });
  watch(() => source.enabled && source.reads > 0 && connection.link === "connected", (now) => now && void catchUp(), { immediate: true });

  const blocked = (thread: HeldThread) => (source.dirty ? SAVE_FIRST : notReady(store.asking || writing(thread)));
  // The running turn can be a later one: a reply is still being checked once its own is over.
  const running = (thread: HeldThread) => writing(thread) && agent.running && !agent.items.some((item) => item.kind === "end" && item.key > thread.since);

  // `words`: null for another wording. Whether the server took it.
  async function ask(thread: HeldThread, words: string | null): Promise<boolean> {
    if (blocked(thread) !== null) return false;
    store.asking = true;
    refused.value[thread.id] = null;
    showAgent();
    try {
      await askedOnceMore(() => refineRewrite(agent.tab, thread.id, words, agent.choice));
      return true;
    } catch (error) {
      if (error instanceof Refusal && error.code === "not_found") end(source.draft, [thread.id]);
      else refused.value[thread.id] = noticeOf(error);
      return false;
    } finally {
      store.asking = false;
    }
  }

  async function send(thread: HeldThread): Promise<void> {
    const words = typed.value[thread.id]?.trim();
    if (words && (await ask(thread, words)) && typed.value[thread.id]?.trim() === words) typed.value[thread.id] = "";
  }

  const searched = (thread: HeldThread) => thread.quote.split(/\s+/).join(" ");

  return reactive({
    problem,
    missed,
    finder,
    typed,
    refused,
    rows: (): Omit<RewriteRow, "id" | "line" | "worst">[] => rows().map(({ held, ...is }) => ({ thread: held, ...is })),
    place,
    blocked,
    running,
    accept: (thread: HeldThread) => accept(thread, latest(thread)!.comment.text),
    again: (thread: HeldThread) => ask(thread, null),
    send,
    stop: () => agent.stop(),
    reject: (thread: HeldThread) => drop(source.draft, [thread.id], running(thread) ? agent.stop() : undefined),
    canFind: (thread: HeldThread) => [...searched(thread)].length <= LONGEST,
    find: (thread: HeldThread) => finder.find(thread.id, searched(thread)),
  });
}

export type RewriteContext = ReturnType<typeof rewriteContext>;
export const REWRITE: InjectionKey<RewriteContext> = Symbol("rewrite cards");
