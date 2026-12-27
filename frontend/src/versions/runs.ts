import { computed, type ComputedRef, type Ref, ref } from "vue";

import { writeProblem } from "@/api/problems";
import { useConfirmStore } from "@/stores/confirm";

export interface Runs {
  busy: Ref<string | null>;
  // `busy` also holds while a confirmation waits for the person, when nothing runs.
  running: ComputedRef<boolean>;
  problem: Ref<string>;
  // The run `problem` is about.
  last: Ref<string>;
  run<T>(what: string, work: () => Promise<T | null>, noun?: "file"): Promise<T | null>;
}

export const WAIT = "Wait for the running action to finish.";

// Whether a run is a backup file's, whose outcome shows beside the files.
export function ofFiles(what: string): boolean {
  return /^(back up|restore|download) /.test(what);
}

// One run at a time on the page. Null: another is running, the person cancelled, or `problem` says why it failed.
export function useRuns(): Runs {
  const busy = ref<string | null>(null);
  const problem = ref("");
  const last = ref("");
  const confirm = useConfirmStore();
  const running = computed(() => busy.value !== null && confirm.pending === null);

  async function run<T>(what: string, work: () => Promise<T | null>, noun?: "file"): Promise<T | null> {
    if (busy.value !== null) return null;
    busy.value = what;
    last.value = what;
    problem.value = "";
    try {
      return await work();
    } catch (error) {
      problem.value = writeProblem(error, noun);
      return null;
    } finally {
      busy.value = null;
    }
  }

  return { busy, running, problem, last, run };
}
