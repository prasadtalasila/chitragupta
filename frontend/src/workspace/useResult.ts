import { computed, type ComputedRef, type Ref } from "vue";

import type { GateFile } from "@/api/generated/draft/gate";
import { useConsoleStore } from "@/stores/console";
import { type Outcome, useOutcomeStore } from "@/stores/outcome";
import { useStepsStore } from "@/stores/steps";

interface Shown {
  outcome: ComputedRef<Outcome | null>;
  gate: ComputedRef<GateFile | null>;
  show(): void;
  showMissing(): void;
  command(): void;
}

// What the line under the toolbar says of the draft whose text on disk is `expect`. `file`: one of its
// dossier's files is shown instead, which holds no citation to go to. `go`: to one missing citation.
export function useResult(draft: () => string, file: () => boolean, expect: Ref<string>, go: (place: Outcome["unknown"][number]) => void): Shown {
  const outcomes = useOutcomeStore();
  const steps = useStepsStore();
  const log = useConsoleStore();
  const outcome = computed(() => {
    const last = outcomes.last[draft()];
    if (last?.expect !== expect.value) return null;
    return file() ? { ...last, unknown: [] } : last;
  });
  const gate = computed(() => (file() ? null : steps.drafts[draft()]?.entry?.gate) ?? null);
  let shown: Outcome["unknown"] = [];
  let next = 0;
  // Each press goes to the next one; another result starts from its first.
  function walk(unknown: Outcome["unknown"]): void {
    if (unknown !== shown) [shown, next] = [unknown, 0];
    go(unknown[next]!);
    next = (next + 1) % unknown.length;
  }
  const show = () => walk((outcome.value ?? gate.value)!.unknown);
  // The steps' own check, whatever the last run said.
  const showMissing = () => walk(gate.value!.unknown);
  return { outcome, gate, show, showMissing, command: () => log.reveal(outcome.value!.entry!) };
}
