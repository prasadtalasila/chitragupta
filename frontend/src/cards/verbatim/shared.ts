import { computed, reactive, watch } from "vue";

import { Refusal } from "@/api/client";
import type { VerbatimCard, VerbatimCardsPayload } from "@/api/generated/review/verbatim-cards";
import { writeProblem } from "@/api/problems";
import { acceptSources, unacceptSources } from "@/api/sources";
import { refileVerbatim } from "@/api/verbatim";
import { perDraft } from "@/cards/perDraft";
import { useOutsideChanges } from "@/cards/sources/outside";
import { busy } from "@/cards/sources/runs";
import { useConsoleStore } from "@/stores/console";

import { keyOf, verbatimReads, type VerbatimSource } from "./reads";
import { HELD, useVerbatimRuns } from "./runs";

export { keyOf, VERBATIM_NAME, type VerbatimSource } from "./reads";

export interface Accepted {
  line: number;
  ids: string[];
}

export const CHANGED = "The passage changed; nothing was accepted.";
const ENDED = "Another check of this draft has just ended; accept again.";
const SHOWN = 5000;

const wordsOf = (card: VerbatimCard) => card.draft.map((run) => run.text).join("").replace(/\s+/g, " ");

// The same passage in a later read: at its line, or where an edit elsewhere moved it. Several that moved are told
// apart only when it matters which is accepted.
function sameAs(card: VerbatimCard, cards: readonly VerbatimCard[]): VerbatimCard | null {
  const found = cards.filter((one) => one.id === card.id && wordsOf(one) === wordsOf(card));
  const there = found.find((one) => one.line === card.line);
  const alike = new Set(found.map((one) => one.agenda_ids.join())).size === 1;
  return there ?? (alike ? found[0]! : null);
}

function createShared(draft: string, enabled: boolean) {
  const runs = useVerbatimRuns();
  const views = new Set<VerbatimSource>();
  const state = reactive({
    payload: null as VerbatimCardsPayload | null,
    busy: false,
    // The card being accepted, and one whose re-file another check refused, with what to say of it.
    accepting: null as { key: string; line: number } | null,
    held: null as { key: string; says: string } | null,
    unread: null as string | null,
    trouble: null as string | null,
    accepted: null as Accepted | null,
  });
  const { load, newest, join, reread, end } = verbatimReads(draft, views, state);
  let timer: ReturnType<typeof setTimeout> | undefined;
  const running = computed(() => Boolean(runs.running[draft]));
  const problem = computed(() => state.trouble ?? state.unread ?? runs.problems[draft] ?? null);

  // A `usage` refusal is an id the filed report does not hold: the draft or the report moved since the cards were read.
  async function write(send: () => Promise<object>): Promise<boolean> {
    try {
      useConsoleStore().payload(await send());
      return true;
    } catch (error) {
      useConsoleStore().refused("review agenda", error);
      const moved = error instanceof Refusal && error.refusal?.reason === "usage";
      state.trouble = moved ? CHANGED : writeProblem(error);
      if (moved) void load();
      return false;
    }
  }

  // Told by reads of its own whether a full run is going: one is followed, and the word goes when it ends.
  async function refused(card: VerbatimCard): Promise<void> {
    const word = (state.held = { key: keyOf(card), says: HELD });
    void load();
    const found = await newest();
    if (state.held?.key !== word.key || found?.scan_running) return;
    state.held = found && { key: word.key, says: ENDED };
  }

  // The agenda accepts only ids the filed report holds: where it lacks one it is re-filed, and the passage found
  // again, since the re-file may give it other ids.
  async function current(card: VerbatimCard): Promise<VerbatimCard | null> {
    if (!card.needs_refile) return card;
    try {
      await refileVerbatim(draft);
    } catch (error) {
      if (busy(error)) await refused(card);
      else state.trouble = writeProblem(error);
      return null;
    }
    void load();
    const found = await newest();
    if (!found) return null;
    const again = sameAs(card, found.cards);
    if (!again) state.trouble = CHANGED;
    return again;
  }

  // The message stays until its Undo has been usable for SHOWN: a write, which disables it, starts the time again.
  async function during<T>(work: () => Promise<T>): Promise<T> {
    clearTimeout(timer);
    state.busy = true;
    state.trouble = null;
    state.held = null;
    try {
      return await work();
    } finally {
      state.busy = false;
      state.accepting = null;
      if (state.accepted) timer = setTimeout(() => (state.accepted = null), SHOWN);
    }
  }

  async function accept(card: VerbatimCard): Promise<void> {
    const done = await during(async () => {
      state.accepting = { key: keyOf(card), line: card.line };
      const now = await current(card);
      if (!now || !(await write(() => acceptSources(draft, now.agenda_ids)))) return false;
      state.accepted = { line: now.line, ids: now.agenda_ids.filter((id) => !now.accepted_ids.includes(id)) };
      return true;
    });
    if (done) await load();
  }

  async function unaccept(ids: readonly string[]): Promise<void> {
    if (await during(() => write(() => unacceptSources(draft, ids)))) await load();
  }

  async function undo(): Promise<void> {
    const { ids } = state.accepted!;
    state.accepted = null;
    await unaccept(ids);
  }

  function saved(text: string): void {
    state.trouble = null;
    state.held = null;
    reread(text);
  }

  function run(): void {
    const { restatements, formats } = state.payload!;
    void runs.run(draft, restatements.run_at, formats);
  }

  watch(
    () => runs.finished[draft],
    () => {
      state.held = null;
      if (enabled) void load();
    },
  );
  const quiet = useOutsideChanges({ draft, enabled }, ["verbatim"], () => void load());
  function stop(): void {
    end();
    clearTimeout(timer);
    quiet();
  }
  return { state, views, running, problem, join, accept, unaccept, undo, saved, run, stop };
}

export const useSharedVerbatim = perDraft<VerbatimSource, ReturnType<typeof createShared>>(createShared);
