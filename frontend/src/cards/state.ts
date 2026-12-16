import { reactive, watch } from "vue";

import { readItem, storageOf, writeItem } from "@/lib/storage";

import type { View } from "./types";

// `filter`: each type's chosen filter keys, none meaning its default.
export interface CardsState {
  hidden: boolean;
  off: string[];
  filter: Record<string, string[]>;
}

export function cardsKey(view: View): string {
  return `chitragupta.cards.${view}`;
}

const strings = (found: unknown): string[] => (Array.isArray(found) ? found.filter((each) => typeof each === "string") : []);

function filtersOf(found: unknown): Record<string, string[]> {
  const entries = found && typeof found === "object" ? Object.entries(found) : [];
  return Object.fromEntries(entries.filter(([, keys]) => Array.isArray(keys) && keys.every((key) => typeof key === "string")));
}

function stored(storage: Storage | null, view: View): { hidden?: unknown; off?: unknown; filter?: unknown } | null {
  try {
    return JSON.parse(readItem(storage, cardsKey(view)) ?? "null");
  } catch {
    return null;
  }
}

// Absent or unreadable: shown in Edit, hidden in Read, each type at its default filter.
export function readCards(storage: Storage | null, view: View): CardsState {
  const found = stored(storage, view);
  const hidden = typeof found?.hidden === "boolean" ? found.hidden : view === "read";
  return { hidden, off: strings(found?.off), filter: filtersOf(found?.filter) };
}

export function useCardsState(view: View): CardsState {
  const storage = storageOf(window, "localStorage");
  const state = reactive(readCards(storage, view));
  watch(state, () => writeItem(storage, cardsKey(view), JSON.stringify(state)), { deep: true });
  return state;
}
