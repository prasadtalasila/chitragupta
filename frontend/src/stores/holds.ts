import { defineStore } from "pinia";
import { ref, watch } from "vue";

import { getDraftText } from "@/api/draftText";
import type { DraftText } from "@/api/generated/api/draft-text";
import { useAgentStore } from "@/stores/agent";

// Whether another tab's agent holds each draft asked about, as the server last said. This tab's own is in its session.
export const useHoldsStore = defineStore("holds", () => {
  const agent = useAgentStore();
  const elsewhere = ref<Record<string, boolean>>({});
  // The number of the last read of each draft, and of the last one answered.
  const asked = new Map<string, number>();
  const answered = new Map<string, number>();
  const turnOf = (draft: string) => (asked.get(draft) ?? 0) + 1;

  function hear(draft: string, turn: number, bound: boolean, mine: boolean): void {
    // An answer that comes after a newer one's is old.
    if (turn <= (answered.get(draft) ?? 0)) return;
    answered.set(draft, turn);
    elsewhere.value[draft] = bound && !mine && agent.holding !== draft;
  }

  // Answered across this tab's own hand-over or take-back, "held" means this tab.
  async function read(draft: string): Promise<DraftText> {
    const turn = turnOf(draft);
    asked.set(draft, turn);
    const before = agent.holding === draft;
    try {
      const found = await getDraftText(draft);
      hear(draft, turn, found.agent_bound === true, before);
      return found;
    } catch (error) {
      elsewhere.value[draft] ??= false;
      throw error;
    }
  }

  // What a save's answer says of it. It only locks: a slow save's "free" may be older than another tab's hand-over.
  function told(draft: string, bound: boolean): void {
    if (!bound) return;
    const turn = turnOf(draft);
    asked.set(draft, turn);
    hear(draft, turn, true, false);
  }

  // Only this tab's own session says that its hold is over. Where another tab took the session, the draft counts as
  // held until the server answers. Here, since the page that shows a draft may have closed before its hold ends.
  watch(
    () => agent.holding,
    (_, before) => {
      if (!before) return;
      const lost = agent.superseded || agent.session === null;
      elsewhere.value[before] = lost;
      if (lost) void read(before).catch(() => undefined);
    },
    { flush: "sync" },
  );

  return { elsewhere, read, told };
});
