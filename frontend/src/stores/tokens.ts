import { defineStore } from "pinia";
import { markRaw } from "vue";

import type { ShowPayload } from "@/api/generated/draft/tokens/show";
import { loadProblem } from "@/api/problems";
import { getTokens, type TokensBy } from "@/api/tokens";

import { Flights } from "./flights";

export interface TokensLoad {
  state: "loading" | "ready" | "error" | "offline";
  payload: ShowPayload | null;
  problem: string | null;
}

export function tokensKey(by: TokensBy, draft: string): string {
  return `${by}|${draft}`;
}

// One answer per grouping and draft, shared by a menu's total and the page that shows it.
export const useTokensStore = defineStore("tokens", {
  state: () => ({ answers: {} as Record<string, TokensLoad>, flights: markRaw(new Flights()) }),
  actions: {
    refresh(by: TokensBy, draft = ""): Promise<void> {
      const key = tokensKey(by, draft);
      return this.flights.ask(key, () => this.load(by, draft));
    },
    ensure(by: TokensBy, draft = ""): Promise<void> {
      return this.flights.join(tokensKey(by, draft), () => this.load(by, draft));
    },
    async load(by: TokensBy, draft: string): Promise<void> {
      const key = tokensKey(by, draft);
      const kept = this.answers[key]?.payload ?? null;
      this.answers[key] = { state: "loading", payload: kept, problem: null };
      try {
        this.answers[key] = { state: "ready", payload: await getTokens(by, draft), problem: null };
      } catch (error) {
        const problem = loadProblem(error, "list");
        this.answers[key] = { state: problem === null ? "offline" : "error", payload: kept, problem };
      }
    },
  },
});
