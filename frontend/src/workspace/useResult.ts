import { computed, type ComputedRef, type Ref } from "vue";

import type { GateFile } from "@/api/generated/draft/gate";
import { useConsoleStore } from "@/stores/console";
import { type Outcome, useOutcomeStore } from "@/stores/outcome";
import { useStepsStore } from "@/stores/steps";

interface Shown {
  outcome: ComputedRef<Outcome | null>;
  gate: ComputedRef<GateFile | null>;
  show(): void;
  command(): void;
}

// What the line under the toolbar says of the draft whose text on disk is `expect`. `go`: to one missing citation.
export function useResult(draft: () => string, expect: Ref<string>, go: (place: Outcome["unknown"][number]) => void): Shown {
  const outcomes = useOutcomeStore();
  const steps = useStepsStore();
  const log = useConsoleStore();
  const outcome = computed(() => {
    const last = outcomes.last[draft()];
    return last?.expect === expect.value ? last : null;
  });
  const gate = computed(() => steps.drafts[draft()]?.entry?.gate ?? null);
  let shown: Outcome["unknown"] = [];
  let next = 0;
  // Each press goes to the next one; another result starts from its first.
  function show(): void {
    const { unknown } = (outcome.value ?? gate.value)!;
    if (unknown !== shown) [shown, next] = [unknown, 0];
    go(unknown[next]!);
    next = (next + 1) % unknown.length;
  }
  return { outcome, gate, show, command: () => log.reveal(outcome.value!.entry!) };
}
