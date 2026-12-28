import { computed, reactive, watch } from "vue";

import type { UncitedCard, UncitedCardsPayload } from "@/api/generated/review/uncited-cards";
import { loadProblem } from "@/api/problems";
import { acceptSources, unacceptSources } from "@/api/sources";
import { Refusal } from "@/api/client";
import { getUncitedCards } from "@/api/uncited";
import { perDraft } from "@/cards/perDraft";
import { useOutsideChanges } from "@/cards/sources/outside";
import type { SourcesSource } from "@/cards/sources/shared";
import { useConsoleStore } from "@/stores/console";

import { useUncitedRuns } from "./runs";

// One view of the draft's Uncited cards, as Sources has them; `outdated` is Sources' to tell.
export type UncitedSource = Omit<SourcesSource, "outdated">;

export interface Accepted {
  line: number;
  id: string;
}

const OFFLINE = "The server is not answering.";
export const CHANGED = "This sentence changed since the last check; re-checking…";
const SHOWN = 5000;

// Two identical sentences in one section share the agenda's id: one row per id and line.
export const keyOf = (card: UncitedCard) => `${card.id}:${card.line}`;
export const UNCITED_NAME = "Uncited";

function place(view: UncitedSource, found: UncitedCardsPayload): void {
  if (!view.editor) return;
  const same = found.fingerprint === view.expect;
  view.editor.track(UNCITED_NAME, found.cards.map((card) => ({ id: keyOf(card), line: card.line, span: same ? card.span : null })));
}

function createShared(draft: string, enabled: boolean) {
  const runs = useUncitedRuns();
  const views = new Set<UncitedSource>();
  const state = reactive({ payload: null as UncitedCardsPayload | null, busy: false, trouble: null as string | null, accepted: null as Accepted | null });
  let asked = 0;
  // `awaiting`: the message that a card was accepted waits for the read that takes the card away.
  let [loading, awaiting] = [false, false];
  let timer: ReturnType<typeof setTimeout> | undefined;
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

  // `fresh`: read after a re-file, which is not re-filed again however it reads.
  async function load(fresh = false): Promise<void> {
    const mine = ++asked;
    loading = true;
    try {
      const found = await getUncitedCards(draft);
      if (mine !== asked) return;
      views.forEach((view) => place(view, found));
      state.payload = found;
      // A refused accept's word stays until the re-file it started has made the report current.
      state.trouble = state.trouble === CHANGED && found.report !== "current" ? CHANGED : null;
      if (found.refile_running) {
        if (!refiling.value) void runs.following(draft);
      } else if (!fresh) nudge();
    } catch (error) {
      if (mine === asked) state.trouble = loadProblem(error, "list") ?? OFFLINE;
    } finally {
      if (mine === asked) {
        loading = false;
        if (awaiting) hold();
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
    place(view, found);
    if (found.fingerprint !== view.expect) void load();
  }

  // A `usage` refusal (an id the filed report does not hold) means the draft or its report moved since the cards were
  // read: said plainly, and read again, which re-files a report that is not current. Any other refusal says its own
  // reason, and reads nothing again, which would clear it.
  async function write(send: () => Promise<object>): Promise<boolean> {
    state.busy = true;
    state.trouble = null;
    try {
      useConsoleStore().payload(await send(), false);
      return true;
    } catch (error) {
      useConsoleStore().refused("review agenda", error, false);
      const moved = error instanceof Refusal && error.refusal?.reason === "usage";
      state.trouble = moved ? CHANGED : (loadProblem(error, "list") ?? OFFLINE);
      if (moved) void load();
      return false;
    } finally {
      state.busy = false;
    }
  }

  // Started once the last read after a write has answered, so Undo has its full time after the card has gone.
  function hold(): void {
    awaiting = false;
    clearTimeout(timer);
    timer = setTimeout(() => (state.accepted = null), SHOWN);
  }

  async function accept(card: UncitedCard): Promise<void> {
    if (!(await write(() => acceptSources(draft, [card.id])))) return;
    clearTimeout(timer);
    state.accepted = { line: card.line, id: card.id };
    awaiting = true;
    await load();
  }

  async function unaccept(id: string): Promise<void> {
    if (!(await write(() => unacceptSources(draft, [id])))) return;
    if (state.accepted?.id === id) state.accepted = null;
    await load();
  }

  async function undo(): Promise<void> {
    clearTimeout(timer);
    await unaccept(state.accepted!.id);
    if (state.accepted) hold();
  }

  // The cards are read live from the saved text; only the filed report, which Accept needs, is re-filed.
  function saved(): void {
    void runs.refile(draft);
    void load(true);
  }

  watch(() => runs.finished[draft], () => enabled && void load(true));
  const quiet = useOutsideChanges({ draft, enabled }, ["uncited"], () => void load());
  function stop(): void {
    asked++;
    clearTimeout(timer);
    quiet();
  }
  const retry = () => void runs.refile(draft);
  return { state, views, refiling, failed, problem, ready, join, nudge, accept, unaccept, undo, saved, retry, stop };
}

export const useSharedUncited = perDraft<UncitedSource, ReturnType<typeof createShared>>(createShared);
