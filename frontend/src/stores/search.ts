import { defineStore } from "pinia";
import { computed, ref } from "vue";

import { searchCorpus } from "@/api/corpus";
import type { RetrieveSearchPayload } from "@/api/generated/draft/retrieve/search";
import { loadProblem } from "@/api/problems";
import { matchLine } from "@/corpus/labels";
import { type Outcome, schedule } from "@/search/schedule";
import { useMarks } from "@/search/useMarks";
import { summaryLine } from "@/search/words";
import { useConsoleStore } from "@/stores/console";
import { useCorpusStore } from "@/stores/corpus";

export const SNIPPET_CHARS = 300;
// The search route's own bound on k.
export const MAX_K = 10_000;

export type SearchState = "idle" | "loading" | "ready" | "error" | "offline";

// Every paper the ranking can score, so the list is a filter, not a top five.
export function sizeOf(parsed: number | undefined): number {
  return Math.min(MAX_K, Math.max(1, parsed ?? 0));
}

export const useSearchStore = defineStore("search", () => {
  const corpus = useCorpusStore();
  const query = ref("");
  const state = ref<SearchState>("idle");
  const problem = ref<string | null>(null);
  const payload = ref<RetrieveSearchPayload | null>(null);
  const active = computed(() => query.value.trim() !== "");
  const busy = computed(() => state.value === "loading");
  const terms = computed(() => payload.value?.terms ?? []);
  const count = computed(() => (payload.value ? matchLine(payload.value.results.length) : ""));
  const marks = useMarks(payload, terms);
  // The search landmark's polite live region: a summary after each result, then each step.
  const said = ref("");

  async function run(text: string): Promise<RetrieveSearchPayload> {
    state.value = "loading";
    await corpus.loadSummary();
    const k = sizeOf(corpus.summary?.counts.parsed);
    return searchCorpus({ q: text, k, chars: SNIPPET_CHARS, collection: corpus.collection });
  }

  function deliver(_text: string, outcome: Outcome<RetrieveSearchPayload>): void {
    if (outcome.ok) useConsoleStore().payload(outcome.value);
    else useConsoleStore().refused("draft retrieve search", outcome.error);
    if (outcome.ok) {
      payload.value = outcome.value;
      problem.value = null;
      state.value = "ready";
      corpus.top();
      marks.forget();
      said.value = summaryLine(marks.counts.value);
      return;
    }
    problem.value = loadProblem(outcome.error, "list");
    state.value = problem.value === null ? "offline" : "error";
  }

  const typed = schedule(run, deliver, () => query.value);

  function clear(): void {
    typed.cancel();
    query.value = "";
    payload.value = null;
    problem.value = null;
    state.value = "idle";
    said.value = "";
    marks.forget();
    corpus.restoreList();
  }

  function type(text: string): void {
    const was = active.value;
    query.value = text;
    if (!active.value) return clear();
    if (!was) corpus.snapshotList();
    typed.type(text);
  }

  function refresh(): void {
    if (active.value) typed.type(query.value);
  }

  return { query, state, problem, payload, active, busy, terms, count, said, ...marks, type, clear, refresh, retry: refresh };
});
