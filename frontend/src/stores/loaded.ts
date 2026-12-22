import { reactive, type Ref, ref, watch } from "vue";

import { loadProblem } from "@/api/problems";

import type { Region } from "./status";

export interface Loaded<T> {
  value: T | null;
  state: Region;
  problem: string | null;
  retry(): void;
}

export interface Request<T> {
  key: string;
  run: () => Promise<T>;
}

// The latest request's answer only: one asked for settings since changed is dropped.
// `keep`: a failed request leaves the last answer in place.
export function loaded<T>(ask: () => Request<T> | null, { keep = false } = {}): Loaded<T> {
  const value = ref<T | null>(null) as Ref<T | null>;
  const state = ref<Region>("idle");
  const problem = ref<string | null>(null);
  let ticket = 0;
  function start(): void {
    const request = ask();
    const mine = ++ticket;
    if (request === null) {
      value.value = null;
      state.value = "idle";
      return;
    }
    state.value = "loading";
    problem.value = null;
    request.run().then(
      (found) => {
        if (mine !== ticket) return;
        value.value = found;
        state.value = "ready";
      },
      (error: unknown) => {
        if (mine !== ticket) return;
        if (!keep) value.value = null;
        problem.value = loadProblem(error, "list");
        state.value = problem.value === null ? "offline" : "error";
      },
    );
  }
  watch(() => ask()?.key ?? null, start, { immediate: true });
  return reactive({ value, state, problem, retry: start }) as Loaded<T>;
}
