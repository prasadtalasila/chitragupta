import { defineStore } from "pinia";

import { getFigures, getTldr } from "@/api/explorer";
import type { FiguresPayload } from "@/api/generated/draft/figures";
import type { TldrShowPayload } from "@/api/generated/draft/tldr/show";
import { getUsage, type Usage } from "@/api/paper";
import { loadProblem } from "@/api/problems";

import type { Region } from "./status";

export interface Line<T> {
  state: Region;
  payload: T | null;
  problem: string | null;
}

type Kind = "figures" | "tldr" | "usage";

const READS = { figures: getFigures, tldr: getTldr, usage: getUsage } as const;

// The detail pane's reads per paper. The corpus's two are asked once; the drafts change as they are written, so usage is asked again.
export const useDetailStore = defineStore("detail", {
  state: () => ({
    figures: {} as Record<string, Line<FiguresPayload>>,
    tldr: {} as Record<string, Line<TldrShowPayload>>,
    usage: {} as Record<string, Line<Usage>>,
  }),
  actions: {
    // After an enrich the figure indexes may have changed; a reader that shows one asks again.
    forgetFigures(): void {
      this.figures = {};
    },
    async read(kind: Kind, citekey: string): Promise<void> {
      const lines = this[kind] as Record<string, Line<unknown>>;
      const state = lines[citekey]?.state;
      if (state === "loading" || (state === "ready" && kind !== "usage")) return;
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
