import { defineStore } from "pinia";

import type { CardRow } from "@/api/profile";
import { writeProblem } from "@/api/problems";

import { Flights } from "./flights";

const flights = new Flights();

// Whom a draft's own scope.md describes: read as a card is, under a name that no card has.
export const DRAFT_READER = "draft-reader";
const OWN = "This draft's reader";

export interface CardChoice {
  name: string;
  label: string;
  disabled: boolean;
}

export const useProfileStore = defineStore("profile", {
  state: () => ({
    // Null until the first answer.
    cards: null as CardRow[] | null,
    notes: [] as string[],
    problem: null as string | null,
  }),
  getters: {
    titleOf: (state) => (name: string): string => (name === DRAFT_READER ? OWN : (state.cards?.find((card) => card.name === name)?.title ?? name)),
    // Its title, and its name too while another card has that title, as a copy and its sample do at first.
    labelOf(state): (name: string) => string {
      return (name) => {
        const title = this.titleOf(name);
        return state.cards?.some((card) => card.name !== name && card.title === title) ? `${title} (${name})` : title;
      };
    },
    // Whether a card a draft recorded was deleted or broken since.
    lost: (state) => (name: string): boolean => state.cards !== null && !state.cards.some((card) => card.name === name && !card.problems),
    // The card a draft recorded.
    recorded(): (name: string) => string {
      return (name) => (this.lost(name) ? `${name} (cannot be used)` : this.labelOf(name));
    },
    choiceOf(): (card: CardRow) => string {
      return (card) => `${this.labelOf(card.name)} (${card.problems ? "has problems" : card.sample ? "sample" : "yours"})`;
    },
    // The author's own cards, then the samples; the one chosen is always among them, though it may be gone; empty is none.
    choices(state): (chosen: string) => CardChoice[] {
      return (chosen) => {
        const rows = (state.cards ?? []).toSorted((one, other) => Number(one.sample) - Number(other.sample));
        const found = rows.map((card) => ({ name: card.name, label: card.name === chosen && card.problems ? this.recorded(chosen) : this.choiceOf(card), disabled: card.problems > 0 }));
        return chosen === "" || rows.some((card) => card.name === chosen) ? found : [{ name: chosen, label: this.recorded(chosen), disabled: true }, ...found];
      };
    },
    // Inside a sentence.
    readerOf(): (name: string) => string {
      return (name) => (name === DRAFT_READER ? "this draft's reader" : this.labelOf(name));
    },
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
