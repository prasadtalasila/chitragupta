import { ref } from "vue";

import { noticeOf } from "@/agent/problems";
import { askedOnceMore, notReady, showAgent } from "@/agent/ready";
import { Refusal } from "@/api/client";
import { refineRewrite } from "@/api/rewrite";
import type { FollowSource } from "@/cards/follow";
import { useAgentStore } from "@/stores/agent";

import { drop, end, type HeldThread, threadsOf } from "./held";
import { useRewriteStore } from "./store";

const SAVE_FIRST = "Save first: the agent reads the saved file";

// A request on its way: how many rounds its thread had and where the stream was when it was sent. `begun`: the server
// took it.
interface Asking {
  rounds: number;
  since: number;
  begun: boolean;
}

// Again, Send and Reject.
export function useRewriteRequests(source: FollowSource) {
  const agent = useAgentStore();
  const store = useRewriteStore();
  // By thread: what is typed in its box, kept while its row is folded, and why its last request was refused.
  const typed = ref<Record<string, string>>({});
  const refused = ref<Record<string, string | null>>({});
  const asking = ref<Record<string, Asking>>({});

  // The stream can tell of a request after the server has answered it.
  const pending = (thread: HeldThread) => asking.value[thread.id]?.rounds === thread.rounds.length;
  const writing = (thread: HeldThread) => thread.state === "writing" || pending(thread);
  const over = (since: number) => agent.items.some((item) => item.kind === "end" && item.key > since);
  const blocked = (thread: HeldThread) => (source.dirty ? SAVE_FIRST : notReady(store.asking || writing(thread)));
  // The running turn can be a later one: a reply is still being checked once its own is over.
  const running = (thread: HeldThread) => thread.state === "writing" && agent.running && !over(thread.since);
  const begun = (thread: HeldThread) => running(thread) || (pending(thread) && asking.value[thread.id]!.begun && !over(asking.value[thread.id]!.since));

  function reject(thread: HeldThread): void {
    const stops = begun(thread);
    if (stops) delete asking.value[thread.id];
    drop(source.draft, [thread.id], stops ? agent.stop() : undefined);
  }

  // Dropped before the server took its request: the turn that begins is nobody's.
  function answered(id: string): void {
    const mine = asking.value[id];
    if (!mine) return;
    mine.begun = true;
    if (threadsOf(source.draft).some((one) => one.id === id)) return;
    delete asking.value[id];
    if (!over(mine.since)) void agent.stop();
  }

  // `words`: null for another wording. Whether the server took it.
  async function ask(thread: HeldThread, words: string | null): Promise<boolean> {
    if (blocked(thread) !== null) return false;
    store.asking = true;
    asking.value[thread.id] = { rounds: thread.rounds.length, since: agent.lastSeq, begun: false };
    refused.value[thread.id] = null;
    showAgent();
    try {
      await askedOnceMore(() => refineRewrite(agent.tab, thread.id, words, agent.choice));
      answered(thread.id);
      return true;
    } catch (error) {
      delete asking.value[thread.id];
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

  const begunIds = () => new Set(Object.keys(asking.value).filter((id) => asking.value[id]!.begun));

  // A state answer is newer than any request the server had taken when it was asked for, `before`, and than no other.
  function answeredAbout(ids: readonly string[], before: ReadonlySet<string>): void {
    for (const id of ids) if (before.has(id)) delete asking.value[id];
  }

  return { typed, refused, writing, blocked, running, begunIds, answeredAbout, ask, send, reject };
}
