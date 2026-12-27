import { defineStore } from "pinia";
import { ref } from "vue";

import type { QueryState as Offered } from "@/api/generated/api/query-state";
import type { QueryRunPayload } from "@/api/generated/draft/query/run";
import type { QueryShowPayload } from "@/api/generated/draft/query/show";
import { loadProblem, writeProblem } from "@/api/problems";
import { getQueryState, type PassageRef, runQuery } from "@/api/query";
import { showQuery } from "@/api/savedQueries";
import { goneFrom } from "@/query/gone";
import type { Asked, QueryUrl } from "@/query/url";
import { counted, nothingIn, type Paper, passagesOf } from "@/query/words";
import { logged } from "@/stores/console";

export type QueryState = "idle" | "loading" | "ready" | "error" | "offline";
export type Result = Pick<QueryRunPayload, "query" | "mode" | "collection" | "terms" | "reranked" | "k" | "papers" | "reason" | "unsearched" | "notes">;
export type SavedSummary = NonNullable<QueryShowPayload["summary"]>;

export interface Changes {
  added: Paper[];
  gone: Paper[];
}

function briefOf(answer: Pick<QueryRunPayload, "reason" | "papers">): string {
  return answer.reason ?? `${counted(answer.papers.length, "paper")}, ${counted(passagesOf(answer.papers).length, "passage")}`;
}

function resultOf(held: QueryShowPayload): Result {
  const { query, mode, collection, terms, reranked, k, papers } = held;
  return { query, mode, collection, terms, reranked, k, papers, reason: papers.length ? null : nothingIn(collection), unsearched: 0, notes: [] };
}

function changesOf(before: readonly Paper[], now: readonly Paper[]): Changes {
  const missing = (from: readonly Paper[], other: readonly Paper[]) => from.filter((paper) => !other.some((found) => found.citekey === paper.citekey));
  return { added: missing(now, before), gone: missing(before, now) };
}

export function refOf({ citekey, kind, index, digest }: PassageRef): PassageRef {
  return { citekey, kind, index, digest };
}

export const useQueryStore = defineStore("query", () => {
  const state = ref<QueryState>("idle");
  const problem = ref<string | null>(null);
  const result = ref<Result | null>(null);
  const ticked = ref(new Set<number>());
  const semantic = ref<Pick<Offered, "available" | "reason"> | null>(null);
  // The lengths the server takes for a summary; null until it has said.
  const lengths = ref<Offered["summary_words"] | null>(null);
  // The saved file this page's Save writes to, as it is on disk; null while there is none.
  const held = ref<QueryShowPayload | null>(null);
  // The results on screen are the file's own.
  const kept = ref(false);
  // What running a saved query again found, against the file.
  const changes = ref<Changes | null>(null);
  // What the last button could not do, and why.
  const notice = ref<string | null>(null);
  const copied = ref(false);
  let latest = 0;

  function settle(next: QueryState, answer: Result | null = null, why: string | null = null): void {
    state.value = next;
    result.value = answer;
    problem.value = why;
    ticked.value = new Set();
    kept.value = false;
    changes.value = null;
    notice.value = null;
    copied.value = false;
  }

  // The latest call alone settles the page; `loaded` runs just after it does.
  async function load<T>(call: () => Promise<T>, answered: (answer: T) => void): Promise<void> {
    latest += 1;
    const mine = latest;
    settle("loading");
    try {
      const answer = await call();
      if (mine === latest) answered(answer);
    } catch (error) {
      const why = loadProblem(error, "list");
      if (mine === latest) settle(why === null ? "offline" : "error", null, why);
    }
  }

  function search({ q, mode, collection }: Asked, answered: (answer: QueryRunPayload) => void): Promise<void> {
    return load(() => logged("draft query run", runQuery(q, mode === "semantic", collection), { open: false, brief: briefOf }), answered);
  }

  function open(id: string): Promise<void> {
    return load(() => logged("draft query show", showQuery(id), { open: false, brief: (answer) => briefOf(resultOf(answer)) }), (answer) => {
      held.value = answer;
      settle("ready", resultOf(answer));
      kept.value = true;
    });
  }

  async function run({ saved, ...asked }: QueryUrl): Promise<void> {
    held.value = null;
    if (saved) return open(saved);
    if (asked.q.trim()) return search(asked, (answer) => settle("ready", answer));
    latest += 1;
    settle("idle");
  }

  // Searches now for the saved query on screen. Its file changes only when the person saves.
  async function again(): Promise<void> {
    const file = held.value!;
    notice.value = null;
    const gone = await goneFrom(file.collection);
    if (held.value !== file) return;
    if (gone !== null) {
      notice.value = gone;
      return;
    }
    await search({ q: file.query, mode: file.mode, collection: file.collection?.slug ?? null }, (answer) => {
      settle("ready", answer);
      changes.value = changesOf(file.papers, answer.papers);
    });
  }

  // Whether the result on screen is this address's, so coming back to the page asks nothing.
  function holds({ q, mode, collection, saved }: QueryUrl): boolean {
    if (state.value !== "ready" || (held.value?.id ?? null) !== saved) return false;
    return saved !== null || (result.value!.query === q && result.value!.mode === mode && (result.value!.collection?.slug ?? null) === collection);
  }

  async function loadSemantic(): Promise<void> {
    try {
      const { available, reason, summary_words } = await getQueryState();
      semantic.value = { available, reason };
      lengths.value = summary_words;
    } catch (error) {
      semantic.value = { available: false, reason: writeProblem(error) };
    }
  }

  function toggle(number: number): void {
    copied.value = false;
    if (!ticked.value.delete(number)) ticked.value.add(number);
  }

  // The ticked passages, or every one shown when none is ticked.
  function chosenRefs(): PassageRef[] {
    const shown = passagesOf(result.value?.papers ?? []);
    return (ticked.value.size ? shown.filter((passage) => ticked.value.has(passage.number)) : shown).map(refOf);
  }

  return { state, problem, result, ticked, semantic, lengths, held, kept, changes, notice, copied, run, again, holds, loadSemantic, toggle, chosenRefs };
});
