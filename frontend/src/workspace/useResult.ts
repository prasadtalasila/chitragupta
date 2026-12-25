import { computed, type ComputedRef, type Ref } from "vue";

import type { GateFile } from "@/api/generated/draft/gate";
import { type Outcome, useOutcomeStore } from "@/stores/outcome";
import { useStepsStore } from "@/stores/steps";

interface Shown {
  outcome: ComputedRef<Outcome | null>;
  gate: ComputedRef<GateFile | null>;
}

// What the line under the toolbar says of the draft whose text on disk is `expect`.
export function useResult(draft: () => string, expect: Ref<string>): Shown {
  const outcomes = useOutcomeStore();
  const steps = useStepsStore();
  const outcome = computed(() => {
    const last = outcomes.last[draft()];
    return last?.expect === expect.value ? last : null;
  });
  return { outcome, gate: computed(() => steps.drafts[draft()]?.entry?.gate ?? null) };
}
