import { type Ref, ref, watch } from "vue";

import { readItem, removeItem, storageOf, writeItem } from "@/lib/storage";

import { CATALOGUE, GUIDED_IDS, stepOf } from "./catalogue";

export function ticksKey(draft: string): string {
  return `chitragupta.steps.${draft}`;
}

// Absent, unreadable or not a list of ids: the guided steps. An id that was merged counts as the step it went to.
export function readTicks(storage: Storage | null, draft: string): string[] {
  try {
    const found: unknown = JSON.parse(readItem(storage, ticksKey(draft)) ?? "null");
    if (Array.isArray(found)) {
      const kept = found.map((id) => stepOf(String(id)));
      return CATALOGUE.filter((step) => kept.includes(step)).map((step) => step.id);
    }
  } catch {
    return [...GUIDED_IDS];
  }
  return [...GUIDED_IDS];
}

export function useTicks(draft: Ref<string>) {
  const storage = storageOf(window, "localStorage");
  const ticked = ref<string[]>(readTicks(storage, draft.value));
  watch(draft, (found) => (ticked.value = readTicks(storage, found)));

  function set(id: string, on: boolean): void {
    const next = new Set(ticked.value);
    if (on) next.add(id);
    else next.delete(id);
    ticked.value = CATALOGUE.map((step) => step.id).filter((each) => next.has(each));
    writeItem(storage, ticksKey(draft.value), JSON.stringify(ticked.value));
  }

  function reset(): void {
    ticked.value = [...GUIDED_IDS];
    removeItem(storage, ticksKey(draft.value));
  }

  return { ticked, set, reset };
}
