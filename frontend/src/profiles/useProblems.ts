import { onScopeDispose, type Ref, ref, watch } from "vue";

import { checkCard, type ProblemRow, problemsOf } from "@/api/profile";
import { writeProblem } from "@/api/problems";

export const PAUSE = 400;

interface Edited {
  // Null while no card is open.
  name: () => string | null;
  text: Ref<string>;
  // The text of the file, whose problems the file itself is asked for; null where there is none.
  disk: () => string | null;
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
      const found = await (asked === disk() ? checkCard(card) : problemsOf(asked));
      if (current()) [problems.value, unchecked.value] = [found, null];
    } catch (error) {
      if (current()) [problems.value, unchecked.value] = [[], writeProblem(error)];
    }
  }

  // Whether the text as it is once the answer comes has no problem; asked again while words are typed meanwhile.
  async function clean(): Promise<boolean> {
    const [card, asked] = [name(), text.value];
    await ask();
    if (card !== name()) return false;
    return asked === text.value ? !problems.value.length && unchecked.value === null : clean();
  }

  watch([name, text], ([card], [before]) => {
    clearTimeout(timer);
    if (card !== before) problems.value = [];
    if (text.value === disk()) void ask();
    else timer = setTimeout(() => void ask(), PAUSE);
  });
  onScopeDispose(() => clearTimeout(timer));

  return { problems, unchecked, ask, clean };
}
