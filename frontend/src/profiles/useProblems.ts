import { onScopeDispose, type Ref, ref, watch } from "vue";

import { checkCard, type ProblemRow, problemsOf } from "@/api/profile";
import { writeProblem } from "@/api/problems";

export const PAUSE = 400;

interface Edited {
  // Null while no card is open.
  name: () => string | null;
  text: Ref<string>;
  // The text of the file, whose problems the file itself is asked for.
  disk: Ref<string>;
}

// What the core finds wrong with the text, asked for once the typing pauses. An answer about an earlier text is dropped.
export function useProblems({ name, text, disk }: Edited) {
  const problems = ref<ProblemRow[]>([]);
  // Why the text could not be checked.
  const unchecked = ref<string | null>(null);
  let timer: ReturnType<typeof setTimeout> | undefined;

  async function ask(): Promise<void> {
    clearTimeout(timer);
    const [card, asked] = [name(), text.value];
    if (card === null) return;
    const current = () => card === name() && asked === text.value;
    try {
      const found = await (asked === disk.value ? checkCard(card) : problemsOf(asked));
      if (current()) [problems.value, unchecked.value] = [found, null];
    } catch (error) {
      if (current()) [problems.value, unchecked.value] = [[], writeProblem(error)];
    }
  }

  watch([name, text], ([card], [before]) => {
    clearTimeout(timer);
    if (card !== before) problems.value = [];
    if (text.value === disk.value) void ask();
    else timer = setTimeout(() => void ask(), PAUSE);
  });
  onScopeDispose(() => clearTimeout(timer));

  return { problems, unchecked, ask };
}
