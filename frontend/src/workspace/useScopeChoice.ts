import { computed, ref, watch } from "vue";

import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import { writeProblem } from "@/api/problems";
import { changedOnDisk } from "@/authored/confirm";

interface ScopeChoice {
  entry: () => StepsEntry;
  // What scope.md records, as the list's value.
  recorded: (entry: StepsEntry) => string;
  // Writes the choice and answers what was written, or null where the person cancelled.
  write: (choice: string) => Promise<string | null>;
  moved: () => void;
}

// A list over one line of scope.md. Whatever became of a choice, it then shows what the file holds.
export function useScopeChoice({ entry, recorded, write, moved }: ScopeChoice) {
  // The choice from the press until its write ends, then the one written until the steps are read again.
  const picked = ref<string | null>(null);
  const written = ref<string | null>(null);
  const problem = ref<string | null>(null);
  const held = computed(() => written.value ?? recorded(entry()));
  const shown = computed(() => picked.value ?? held.value);

  watch(entry, () => ([picked.value, written.value] = [null, null]));

  async function change(event: Event): Promise<void> {
    const choice = (event.target as HTMLSelectElement).value;
    [picked.value, problem.value] = [choice, null];
    try {
      const done = await write(choice);
      if (done !== null) {
        written.value = done;
        moved();
      }
    } catch (error) {
      problem.value = writeProblem(error);
      if (changedOnDisk(error)) moved();
    }
    picked.value = null;
  }

  return { held, shown, problem, change };
}
