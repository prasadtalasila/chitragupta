import { computed, inject, type InjectionKey, ref, watch } from "vue";

import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import { writeProblem } from "@/api/problems";
import { changedOnDisk } from "@/authored/confirm";
import { useStepsStore } from "@/stores/steps";

// Reads again what the page shows of a draft, and ends once a read of its steps begun after the call has landed. The
// page provides it: a step may be built again while a write is out, and what the old one emits then goes nowhere.
export const REREAD: InjectionKey<(draft: string) => Promise<void>> = Symbol("reread");

interface ScopeChoice {
  draft: () => string;
  entry: () => StepsEntry;
  // What scope.md records, as the list's value.
  recorded: (entry: StepsEntry) => string;
  // Writes the choice and answers what was written, or null where the person cancelled.
  write: (choice: string) => Promise<string | null>;
}

// A list over one line of scope.md. Whatever became of a choice, it then shows what the file holds.
export function useScopeChoice({ draft, entry, recorded, write }: ScopeChoice) {
  const steps = useStepsStore();
  const reread = inject(REREAD)!;
  // The choice from the press until its write ends, then the one written until the steps are read after it.
  const picked = ref<string | null>(null);
  const written = ref<string | null>(null);
  const problem = ref<string | null>(null);
  const held = computed(() => written.value ?? recorded(entry()));
  const shown = computed(() => picked.value ?? held.value);
  let latest = 0;
  // Writes not yet followed by a read: until then an entry may be older than the last of them.
  let unread = 0;

  watch(entry, () => unread || (written.value = null));

  async function follow(): Promise<void> {
    unread += 1;
    await reread(draft());
    unread -= 1;
    if (!unread && steps.drafts[draft()]!.state === "ready") written.value = null;
  }

  async function change(event: Event): Promise<void> {
    const choice = (event.target as HTMLSelectElement).value;
    const turn = (latest += 1);
    [picked.value, problem.value] = [choice, null];
    try {
      const done = await write(choice);
      if (done !== null) {
        written.value = done;
        void follow();
      }
    } catch (error) {
      problem.value = writeProblem(error);
      if (changedOnDisk(error)) void follow();
    }
    if (turn === latest) picked.value = null;
  }

  return { held, shown, problem, change };
}
