import { defineStore } from "pinia";

import { getFigures, getTldr } from "@/api/explorer";
import type { FiguresPayload } from "@/api/generated/draft/figures";
import type { TldrShowPayload } from "@/api/generated/draft/tldr/show";
import { loadProblem } from "@/api/problems";

import type { Region } from "./status";

export interface Line<T> {
  state: Region;
  payload: T | null;
  problem: string | null;
}

type Kind = "figures" | "tldr";

const READS = { figures: getFigures, tldr: getTldr } as const;

// The detail pane's two reads per paper, each asked once: a selection that rests again finds them here.
export const useDetailStore = defineStore("detail", {
  state: () => ({
    figures: {} as Record<string, Line<FiguresPayload>>,
    tldr: {} as Record<string, Line<TldrShowPayload>>,
  }),
  actions: {
    async read(kind: Kind, citekey: string): Promise<void> {
      const lines = this[kind] as Record<string, Line<unknown>>;
      const state = lines[citekey]?.state;
      if (state === "ready" || state === "loading") return;
      lines[citekey] = { state: "loading", payload: null, problem: null };
      try {
        lines[citekey] = { state: "ready", payload: await READS[kind](citekey), problem: null };
      } catch (error) {
        const problem = loadProblem(error, "list");
        lines[citekey] = { state: problem === null ? "offline" : "error", payload: null, problem };
      }
    },
  },
});
