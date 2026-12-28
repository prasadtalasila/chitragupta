import { computed, inject, type InjectionKey, type Ref, ref, watch } from "vue";

import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import { useAgentStore } from "@/stores/agent";
import { useStepsStore } from "@/stores/steps";

import { useHold } from "./hold";

interface Asked {
  draft: () => string;
  entry: () => StepsEntry | null;
  // The document's own text is still being read.
  reading: () => boolean;
}

// `settled`: what the page draws above the toolbar, which the draft's text decides, is there. `placed`: the drafts whose
// tools this page has shown, since each step draws a toolbar of its own.
export interface Placing {
  settled: Readonly<Ref<boolean>>;
  placed: Set<string>;
}
export const PLACING: InjectionKey<Placing> = Symbol("placing");

function latched(now: () => boolean, before = false): Readonly<Ref<boolean>> {
  const found = ref(before || now());
  watch(now, (ready) => ready && (found.value = true));
  return found;
}

// Whether each part of a draft's toolbar is where it stays: shown before, it would move from under a press. The view
// switch is first in the row, so only what goes above it moves it: a strip, which a draft held by this tab's agent has not.
// The steps say which other tools there are, and the agent's session who writes. Once placed they stay shown.
export function usePlaced({ draft, entry, reading }: Asked): { viewed: Readonly<Ref<boolean>>; placed: Readonly<Ref<boolean>> } {
  const agent = useAgentStore();
  const steps = useStepsStore();
  const { held, known } = useHold(draft);
  const { settled, placed: shown } = inject(PLACING, () => ({ settled: ref(true), placed: new Set<string>() }), true);
  const above = computed(() => known.value && settled.value && !(held.value && agent.awaited));
  const ready = computed(() => above.value && !reading() && !agent.awaited && (entry() !== null || steps.drafts[draft()]?.state !== "loading"));
  const placed = latched(() => ready.value, shown.has(draft()));
  watch(placed, (now) => now && shown.add(draft()), { immediate: true });
  return { viewed: latched(() => above.value, placed.value), placed };
}
