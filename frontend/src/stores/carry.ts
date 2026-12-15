import { defineStore } from "pinia";

import type { Carried } from "@/api/generated/api/carried";

// The last carry this page applied, shown on its target until Undo or Close, and the target's "carried" chip, which
// stays until that draft is next saved.
export const useCarryStore = defineStore("carry", {
  state: () => ({ result: null as Carried | null, chips: {} as Record<string, { carry: string; line: number }> }),
  actions: {
    carried(answer: Carried): void {
      this.result = answer;
      this.chips[answer.target] = { carry: answer.carry!, line: answer.position.line };
    },
    close(): void {
      this.result = null;
    },
    undone(draft: string, carry: string): void {
      if (this.result?.carry === carry) this.result = null;
      if (this.chips[draft]?.carry === carry) delete this.chips[draft];
    },
    saved(draft: string): void {
      delete this.chips[draft];
    },
  },
});
