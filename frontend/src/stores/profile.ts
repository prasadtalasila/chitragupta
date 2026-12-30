import { defineStore } from "pinia";

import type { CardRow } from "@/api/profile";
import { writeProblem } from "@/api/problems";

import { Flights } from "./flights";

const flights = new Flights();

export const useProfileStore = defineStore("profile", {
  state: () => ({
    // Null until the first answer.
    cards: null as CardRow[] | null,
    notes: [] as string[],
    problem: null as string | null,
  }),
  getters: {
    titleOf: (state) => (name: string): string => state.cards?.find((card) => card.name === name)?.title ?? name,
  },
  actions: {
    // A failed read leaves the cards last read in place.
    load(): Promise<void> {
      return flights.ask("cards", async () => {
        try {
          const { listCards } = await import("@/api/profile");
          const { cards, notes } = await listCards();
          this.$patch({ cards, notes, problem: null });
        } catch (error) {
          this.problem = writeProblem(error);
        }
      });
    },
  },
});
