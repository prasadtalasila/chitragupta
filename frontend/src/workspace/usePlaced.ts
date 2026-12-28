import { computed, type Ref, ref, watch } from "vue";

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

// Whether each of a draft's tools is where it stays: shown before, one would move from under a press. The steps say
// which there are, the document's text whether Carry is one, the draft's text whether a strip goes above them, and the
// agent's session who writes. Once placed they stay shown.
export function usePlaced({ draft, entry, reading }: Asked): Readonly<Ref<boolean>> {
  const agent = useAgentStore();
  const steps = useStepsStore();
  const { known } = useHold(draft);
  const ready = computed(() => known.value && !reading() && !agent.awaited && (entry() !== null || steps.drafts[draft()]?.state !== "loading"));
  const placed = ref(ready.value);
  watch(ready, (now) => now && (placed.value = true));
  return placed;
}
