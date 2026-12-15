import { reactive, watch } from "vue";

import { readItem, storageOf, writeItem } from "@/lib/storage";

import type { View } from "./types";

export interface CardsState {
  hidden: boolean;
  off: string[];
  filter: Record<string, string>;
}

export function cardsKey(view: View): string {
  return `chitragupta.cards.${view}`;
}

function fresh(): CardsState {
  return { hidden: false, off: [], filter: {} };
}

// Absent or unreadable: everything shown, each type at its default filter.
export function readCards(storage: Storage | null, view: View): CardsState {
  try {
    const found = JSON.parse(readItem(storage, cardsKey(view)) ?? "null") as Partial<CardsState> | null;
    return { hidden: found?.hidden === true, off: Array.isArray(found?.off) ? found.off : [], filter: { ...found?.filter } };
  } catch {
    return fresh();
  }
}

export function useCardsState(view: View): CardsState {
  const storage = storageOf(window, "localStorage");
  const state = reactive(readCards(storage, view));
  watch(state, () => writeItem(storage, cardsKey(view), JSON.stringify(state)), { deep: true });
  return state;
}
