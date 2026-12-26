import { type Ref, ref } from "vue";

import { writeProblem } from "@/api/problems";

export interface Runs {
  busy: Ref<string | null>;
  problem: Ref<string>;
  run<T>(what: string, work: () => Promise<T | null>, noun?: "file"): Promise<T | null>;
}

// One run at a time on the page. Null: another is running, the person cancelled, or `problem` says why it failed.
export function useRuns(): Runs {
  const busy = ref<string | null>(null);
  const problem = ref("");

  async function run<T>(what: string, work: () => Promise<T | null>, noun?: "file"): Promise<T | null> {
    if (busy.value !== null) return null;
    busy.value = what;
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

  return { busy, problem, run };
}
