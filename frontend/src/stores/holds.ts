import { defineStore } from "pinia";

import { getDraftText } from "@/api/draftText";
import type { DraftText } from "@/api/generated/api/draft-text";
import { useAgentStore } from "@/stores/agent";

// The number of the last read of each draft, and of the last one answered.
const asked = new Map<string, number>();
const answered = new Map<string, number>();

// Whether another tab's agent holds each draft asked about, as the server last said. This tab's own is in its session.
export const useHoldsStore = defineStore("holds", {
  state: () => ({ elsewhere: {} as Record<string, boolean> }),
  actions: {
    // Answered across this tab's own hand-over or take-back, "held" means this tab.
    async read(draft: string): Promise<DraftText> {
      const agent = useAgentStore();
      const mine = () => agent.holding === draft;
      const turn = (asked.get(draft) ?? 0) + 1;
      asked.set(draft, turn);
      const before = mine();
      try {
        const found = await getDraftText(draft);
        // An answer that comes after a newer one's is old.
        if (turn > (answered.get(draft) ?? 0)) {
          answered.set(draft, turn);
          this.elsewhere[draft] = found.agent_bound === true && !before && !mine();
        }
        return found;
      } catch (error) {
        this.elsewhere[draft] ??= false;
        throw error;
      }
    },
  },
});
