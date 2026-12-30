import { computed, reactive, watch } from "vue";

import { Refusal } from "@/api/client";
import type { UncitedCard, UncitedCardsPayload } from "@/api/generated/review/uncited-cards";
import { writeProblem } from "@/api/problems";
import { getUncitedCards } from "@/api/uncited";
import { type Accepted, useAccepting } from "@/cards/accepting";
import { useOutsideChanges } from "@/cards/outside";
import { perDraft } from "@/cards/perDraft";
import { type CardSource, place } from "@/cards/placed";

import { useUncitedRuns } from "./runs";

export type UncitedSource = CardSource;

export const CHANGED = "This sentence changed since the last check; re-checking…";

// Two identical sentences in one section share the agenda's id: one row per id and line.
export const keyOf = (card: UncitedCard) => `${card.id}:${card.line}`;
export const UNCITED_NAME = "Uncited";

function createShared(draft: string, enabled: boolean) {
  const runs = useUncitedRuns();
  const views = new Set<UncitedSource>();
  const state = reactive({ payload: null as UncitedCardsPayload | null, busy: false, trouble: null as string | null, accepted: null as Accepted | null });
  let asked = 0;
  let loading = false;
  const accepting = useAccepting({ draft, state, reread: () => load(), refused });
  const refiling = computed(() => Boolean(runs.refiling[draft]));
  // `agenda --accept` resolves ids against the filed report, so Accept waits for a current one.
  const ready = computed(() => state.payload?.report === "current" && !state.payload.refile_running && !refiling.value);
  // A re-file that failed matters only while Accept still waits on it; a refusal's own word outranks it, and "changed" yields to it.
  const refileProblem = computed(() => (ready.value ? null : (runs.problems[draft] ?? null)));
  const failed = computed(() => !refiling.value && refileProblem.value !== null);
  const problem = computed(() => {
    const said = state.trouble;
    return (said !== CHANGED ? said : null) ?? refileProblem.value ?? said;
  });

  // `fresh`: read after a re-file of this page's, which is not re-filed again however it reads.
  async function load(fresh = false): Promise<void> {
    const mine = ++asked;
    loading = true;
    try {
      const found = await getUncitedCards(draft);
      if (mine !== asked) return;
      views.forEach((view) => place(view, UNCITED_NAME, keyOf, found));
      state.payload = found;
      // A refused accept's word stays until the re-file it started has made the report current.
      state.trouble = state.trouble === CHANGED && found.report !== "current" ? CHANGED : null;
      if (found.refile_running) {
        if (!refiling.value) void runs.following(draft);
      } else if (!fresh) nudge();
    } catch (error) {
      if (mine === asked) state.trouble = writeProblem(error);
    } finally {
      if (mine === asked) {
        loading = false;
        accepting.settled();
      }
    }
  }

  function nudge(): void {
    const eager = [...views].some((view) => view.eager);
    if (eager && state.payload!.report !== "current" && !refiling.value) void runs.refile(draft);
  }

  function join(view: UncitedSource): void {
    const found = state.payload;
    if (!found) {
      if (!loading) void load();
      return;
    }
    place(view, UNCITED_NAME, keyOf, found);
    if (found.fingerprint !== view.expect) void load();
    else nudge();
  }

  // A `usage` refusal (an id the filed report does not hold) means the draft or its report moved since the cards were
  // read: said plainly, and read again, which re-files a report that is not current. Any other refusal says its own
  // reason, and reads nothing again, which would clear it.
  function refused(error: unknown): string | null {
    if (!(error instanceof Refusal) || error.refusal?.reason !== "usage") return null;
    void load();
    return CHANGED;
  }

  const accept = (card: UncitedCard) => accepting.accept([card.id], { line: card.line, ids: [card.id] });

  // The cards are read live from the saved text; only the filed report, which Accept needs, is re-filed.
  function saved(): void {
    void runs.refile(draft);
    void load(true);
  }

  watch(() => runs.finished[draft], () => enabled && void load(!runs.followed[draft]));
  const quiet = useOutsideChanges({ draft, enabled }, ["uncited"], () => void load());
  function stop(): void {
    asked++;
    accepting.stop();
    quiet();
  }
  const retry = () => void runs.refile(draft);
  return { state, views, refiling, failed, problem, ready, join, nudge, accept, unaccept: accepting.unaccept, undo: accepting.undo, saved, retry, stop };
}

export const useSharedUncited = perDraft<UncitedSource, ReturnType<typeof createShared>>(createShared);
