import { computed, reactive, watch } from "vue";

import { Refusal } from "@/api/client";
import type { VerbatimCard, VerbatimCardsPayload } from "@/api/generated/review/verbatim-cards";
import { writeProblem } from "@/api/problems";
import { acceptSources, unacceptSources } from "@/api/sources";
import { refileVerbatim } from "@/api/verbatim";
import { type Accepted, SHOWN } from "@/cards/accepting";
import { perDraft } from "@/cards/perDraft";
import { useOutsideChanges } from "@/cards/outside";
import { busy } from "@/cards/runs";
import { useConsoleStore } from "@/stores/console";

import { keyOf, verbatimReads, type VerbatimSource } from "./reads";
import { HELD, useVerbatimRuns } from "./runs";

export { keyOf, VERBATIM_NAME, type VerbatimSource } from "./reads";

export const CHANGED = "The passage changed; nothing was accepted.";
export const BEHIND = "The filed report is behind the draft; nothing was accepted. Accept again.";
const ENDED = "Another check of this draft has just ended; accept again.";
// How often one accept re-files the report.
const FILES = 3;

const usage = (error: unknown) => error instanceof Refusal && error.refusal?.reason === "usage";
const wordsOf = (card: VerbatimCard) => card.draft.map((run) => run.text).join("").replace(/\s+/g, " ");

// The same passage in a later read, wherever it is now. Its agenda ids say which: they hash its section with its words,
// where `id` is alike for the same words in two sections, each accepted apart. Copies in one section share them.
export function sameAs(card: VerbatimCard, cards: readonly VerbatimCard[]): VerbatimCard | null {
  return cards.find((one) => card.agenda_ids.every((id) => one.agenda_ids.includes(id)) && wordsOf(one) === wordsOf(card)) ?? null;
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

  // The refusal, or null once written.
  async function write(send: () => Promise<object>): Promise<unknown> {
    try {
      useConsoleStore().payload(await send(), false);
      return null;
    } catch (error) {
      useConsoleStore().refused("review agenda", error, false);
      state.trouble = writeProblem(error);
      return error;
    }
  }

  // The passage in the newest completed read, or null with the reason said.
  async function again(card: VerbatimCard): Promise<VerbatimCard | null> {
    void load();
    const found = await newest();
    const now = found && sameAs(card, found.cards);
    if (found && !now) state.trouble = CHANGED;
    return now;
  }

  // Told by reads of its own whether a full run is going: one is followed, and the word goes when it ends.
  async function refused(card: VerbatimCard): Promise<void> {
    const word = (state.held = { key: keyOf(card), says: HELD });
    void load();
    const found = await newest();
    if (state.held?.key !== word.key || found?.scan_running) return;
    state.held = found && { key: word.key, says: ENDED };
  }

  // The agenda accepts only ids the filed report holds: where it lacks one it is re-filed and the passage found again,
  // and once more when a save meanwhile left the new report behind too.
  async function current(card: VerbatimCard): Promise<VerbatimCard | null> {
    let now: VerbatimCard | null = card;
    for (let files = 0; now?.needs_refile; files++) {
      if (files === FILES) {
        state.trouble = BEHIND;
        return null;
      }
      try {
        await refileVerbatim(draft);
      } catch (error) {
        if (busy(error)) await refused(now);
        else state.trouble = writeProblem(error);
        return null;
      }
      now = await again(card);
    }
    return now;
  }

  // The ids of the card the person clicked, never one a paper synced since has added to it: that was not judged.
  // A `usage` refusal is an id the filed report does not hold: only a read says whether the passage changed.
  async function record(card: VerbatimCard): Promise<boolean> {
    const refusal = await write(() => acceptSources(draft, card.agenda_ids));
    if (!refusal) return true;
    if (!usage(refusal)) return false;
    state.trouble = null;
    if (await again(card)) state.trouble = BEHIND;
    return false;
  }

  function hold(): void {
    if (state.accepted) timer = setTimeout(() => (state.accepted = null), SHOWN);
  }

  // The message stays until its Undo has been usable for SHOWN: a write, which disables it, starts the time again,
  // and an accept starts it only once the read after it has taken the card away.
  async function during<T>(work: () => Promise<T>, held = true): Promise<T> {
    clearTimeout(timer);
    state.busy = true;
    state.trouble = null;
    state.held = null;
    try {
      return await work();
    } finally {
      state.busy = false;
      state.accepting = null;
      if (held) hold();
    }
  }

  async function accept(card: VerbatimCard): Promise<void> {
    const done = await during(async () => {
      state.accepting = { key: keyOf(card), line: card.line };
      const now = await current(card);
      if (!now || !(await record(card))) return false;
      state.accepted = { line: now.line, ids: card.agenda_ids.filter((id) => !now.accepted_ids.includes(id)) };
      return true;
    }, false);
    if (done) {
      void load();
      await newest();
    }
    clearTimeout(timer);
    hold();
  }

  async function unaccept(ids: readonly string[]): Promise<void> {
    const refusal = await during(async () => {
      const refusal = await write(() => unacceptSources(draft, ids));
      if (!refusal && state.accepted?.ids.every((id) => ids.includes(id))) state.accepted = null;
      return refusal;
    });
    if (!refusal || usage(refusal)) await load();
  }

  async function undo(): Promise<void> {
    await unaccept(state.accepted!.ids);
  }

  function dismiss(): void {
    state.trouble = null;
    state.unread = null;
    runs.problems[draft] = null;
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
  const halt = () => runs.stop(draft);
  return { halt, state, views, running, problem, join, accept, unaccept, undo, dismiss, saved, run, stop };
}

export const useSharedVerbatim = perDraft<VerbatimSource, ReturnType<typeof createShared>>(createShared);
