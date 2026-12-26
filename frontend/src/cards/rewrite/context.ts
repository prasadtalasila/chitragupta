import { type InjectionKey, nextTick, reactive, watch } from "vue";

import type { RewriteThread } from "@/api/generated/api/agent-rewrite-state";
import { rewriteState } from "@/api/rewrite";
import { useFindSource } from "@/cards/findSource";
import { type FollowSource, useFollowed } from "@/cards/follow";
import type { CardRow } from "@/cards/types";
import { useAgentStore } from "@/stores/agent";
import { useConnectionStore } from "@/stores/connection";
import { useShellStore } from "@/stores/shell";

import { end, type HeldThread, hold, keep, latest, settle, shortOf, take, threadsOf } from "./held";
import { useRewriteRequests } from "./requests";
import { useRewriteStore } from "./store";

export const REWRITE_NAME = "Rewrite";
export const ENDED = "The webapp no longer holds that rewrite. Select the words again.";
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
  return reply ? `Suggested: ${reply.comment.text}` : `No rewrite: ${why!.replace(/^Not shown: /, "")}`;
}

export function rewriteContext(source: FollowSource) {
  const agent = useAgentStore();
  const connection = useConnectionStore();
  const shell = useShellStore();
  const store = useRewriteStore();
  const { problem, missed, rows, place, accept: put } = useFollowed<HeldThread>(source, { name: REWRITE_NAME, many: "rewrites", of: threadsOf, keep, keyOf: (one) => one.id.slice(0, 8) });
  const finder = useFindSource(() => source.draft.endsWith(".tex"));
  const { typed, refused, writing, blocked, running, begunIds, answeredAbout, ask, send, reject } = useRewriteRequests(source);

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
    const sent = ids.slice(-MOST);
    const begun = begunIds();
    const told = await rewriteState(agent.tab, sent).catch(() => null);
    if (!told) return;
    const unmoved = (id: string) => threadsOf(source.draft).find((one) => one.id === id)?.rounds === before.find((one) => one.id === id)?.rounds;
    const news = told.filter((one) => unmoved(one.id));
    for (const one of news) hold(one, agent.lastSeq);
    end(source.draft, sent.filter((id) => unmoved(id) && !told.some((one) => one.id === id)));
    settle(sent);
    answeredAbout(sent, begun);
    const missed = news.findLast((one) => one.state !== "writing" && before.some((held) => held.id === one.id && held.state === "writing"));
    if (missed) void say(saidOf(missed));
    if (news.length) void place();
  }

  watch(() => [source.enabled && source.reads, agent.rewrites.length] as const, ([reads]) => reads && arrived(take(source.draft)), { immediate: true });
  watch(() => [source.enabled && source.reads, source.saves] as const, ([reads]) => reads && void place(), { immediate: true });
  watch(() => source.enabled && source.reads > 0 && connection.link === "connected", (now) => now && void catchUp(), { immediate: true });

  function accept(thread: HeldThread): void {
    if (writing(thread)) return;
    const { id, text } = latest(thread)!.comment;
    put(thread, id, text, thread.run!);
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
    writing,
    accept,
    again: (thread: HeldThread) => ask(thread, null),
    send,
    stop: () => agent.stop(),
    reject,
    canFind: (thread: HeldThread) => [...searched(thread)].length <= LONGEST,
    find: (thread: HeldThread) => finder.find(thread.id, searched(thread)),
  });
}

export type RewriteContext = ReturnType<typeof rewriteContext>;
export const REWRITE: InjectionKey<RewriteContext> = Symbol("rewrite cards");
