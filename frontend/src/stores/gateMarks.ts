import { defineStore } from "pinia";

import type { GatePayload } from "@/api/generated/draft/gate";

// The citekeys the last gate of each draft called unknown, which Read marks.
export const useGateMarksStore = defineStore("gateMarks", {
  state: () => ({ unknown: {} as Record<string, string[]> }),
  actions: {
    gated(draft: string, gate: GatePayload): void {
      this.unknown[draft] = gate.files.flatMap((file) => file.unknown.map((found) => found.citekey));
    },
  },
});
