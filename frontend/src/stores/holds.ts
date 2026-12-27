import { defineStore } from "pinia";

import { getDraftText } from "@/api/draftText";
import type { DraftText } from "@/api/generated/api/draft-text";
import { useAgentStore } from "@/stores/agent";

// Whether another tab's agent holds each draft asked about, as the server last said. This tab's own is in its session.
export const useHoldsStore = defineStore("holds", {
  state: () => ({ elsewhere: {} as Record<string, boolean> }),
  actions: {
    // Answered across this tab's own hand-over or take-back, "held" means this tab.
    async read(draft: string): Promise<DraftText> {
      const agent = useAgentStore();
      const mine = () => agent.session?.binding?.draft === draft;
      const before = mine();
      try {
        const found = await getDraftText(draft);
        this.elsewhere[draft] = found.agent_bound === true && !before && !mine();
        return found;
      } catch (error) {
        this.elsewhere[draft] ??= false;
        throw error;
      }
    },
  },
});
