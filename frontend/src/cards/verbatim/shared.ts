import { computed, reactive, watch } from "vue";

import { Refusal } from "@/api/client";
import type { VerbatimCard, VerbatimCardsPayload } from "@/api/generated/review/verbatim-cards";
import { writeProblem } from "@/api/problems";
import { acceptSources, unacceptSources } from "@/api/sources";
import { refileVerbatim } from "@/api/verbatim";
import { perDraft } from "@/cards/perDraft";
import { useOutsideChanges } from "@/cards/sources/outside";
import { busy, later, TRIES } from "@/cards/sources/runs";
import type { SourcesSource } from "@/cards/sources/shared";
import { useConsoleStore } from "@/stores/console";

import { useVerbatimRuns, WAITED } from "./runs";

// One view of the draft's Verbatim cards, as Sources has them; `outdated` is Sources' to tell, and nothing here is
// started by a view coming into sight.
export type VerbatimSource = Omit<SourcesSource, "outdated" | "eager">;

export interface Accepted {
  line: number;
  ids: string[];
}

export const CHANGED = "The passage changed; nothing was accepted.";
const SHOWN = 5000;

// The same words twice in one section share an id: one row per id and line.
export const keyOf = (card: VerbatimCard) => `${card.id}:${card.line}`;
export const VERBATIM_NAME = "Verbatim";
const wordsOf = (card: VerbatimCard) => card.draft.map((run) => run.text).join("");

function place(view: VerbatimSource, found: VerbatimCardsPayload): void {
  if (!view.editor) return;
  const same = found.fingerprint === view.expect;
  view.editor.track(VERBATIM_NAME, found.cards.map((card) => ({ id: keyOf(card), line: card.line, span: same ? card.span : null })));
}

function createShared(draft: string, enabled: boolean) {
  const runs = useVerbatimRuns();
  const views = new Set<VerbatimSource>();
  const state = reactive({
    payload: null as VerbatimCardsPayload | null,
    busy: false,
    // The card being accepted, and one whose re-file a full run refused, by key.
    accepting: null as string | null,
    held: null as string | null,
    unread: null as string | null,
    trouble: null as string | null,
    accepted: null as Accepted | null,
  });
  let asked = 0;
  // The text the running read is of, by fingerprint; empty for a read of whatever the file holds, null for none.
  let reading: string | null = null;
  let timer: ReturnType<typeof setTimeout> | undefined;
  const running = computed(() => Boolean(runs.running[draft]));
  const problem = computed(() => state.trouble ?? state.unread ?? runs.problems[draft] ?? null);

  // Another page's read of the same draft, or this one's from before a reload, is refused beside: asked again until
  // it answers.
  async function read(mine: number): Promise<VerbatimCardsPayload | null> {
    for (let tries = 0; mine === asked; tries++) {
      try {
        return await runs.read(draft, () => mine === asked);
      } catch (error) {
        if (!busy(error)) throw error;
        if (tries >= TRIES) throw new Refusal("conflict", "", { reason: "conflict", message: WAITED, exit_code: 1 });
      }
      await later();
    }
    return null;
  }

  // Null when the read failed, which `unread` says, or a later one overtook it.
  async function load(text = ""): Promise<VerbatimCardsPayload | null> {
    const mine = ++asked;
    reading = text;
    state.unread = null;
    try {
      const found = await read(mine);
      if (!found || mine !== asked) return null;
      views.forEach((view) => place(view, found));
      state.payload = found;
      if (found.scan_running && !running.value) void runs.following(draft);
      return found;
    } catch (error) {
      if (mine === asked) {
        state.unread = writeProblem(error);
        // Cards of text a view no longer shows are not kept.
        if ([...views].some((view) => view.expect !== state.payload?.fingerprint)) state.payload = null;
      }
      return null;
    } finally {
      if (mine === asked) reading = null;
    }
  }

  function join(view: VerbatimSource): void {
    const found = state.payload;
    if (!found) {
      if (reading === null) void load(view.expect);
      return;
    }
    place(view, found);
    if (found.fingerprint !== view.expect) reread(view.expect);
  }

  // A save is told by the view that made it and by the one that shows it: one read serves both.
  function reread(text: string): void {
    if (reading !== text) void load(text);
  }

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

  // The agenda accepts only ids the filed report holds: where it lacks one it is re-filed, and the card found again
  // by its key, since the re-file may give it other ids.
  async function current(card: VerbatimCard): Promise<VerbatimCard | null> {
    if (!card.needs_refile) return card;
    try {
      await refileVerbatim(draft);
    } catch (error) {
      if (busy(error)) state.held = keyOf(card);
      else state.trouble = writeProblem(error);
      return null;
    }
    const found = await load();
    const again = found?.cards.find((one) => keyOf(one) === keyOf(card) && wordsOf(one) === wordsOf(card));
    if (!again && !state.unread) state.trouble = CHANGED;
    return again ?? null;
  }

  async function during(work: () => Promise<void>): Promise<void> {
    state.busy = true;
    state.trouble = null;
    state.held = null;
    try {
      await work();
    } finally {
      state.busy = false;
      state.accepting = null;
    }
  }

  const accept = (card: VerbatimCard) =>
    during(async () => {
      state.accepting = keyOf(card);
      const now = await current(card);
      if (!now || !(await write(() => acceptSources(draft, now.agenda_ids)))) return;
      clearTimeout(timer);
      state.accepted = { line: now.line, ids: now.agenda_ids.filter((id) => !now.accepted_ids.includes(id)) };
      timer = setTimeout(() => (state.accepted = null), SHOWN);
      await load();
    });

  const unaccept = (ids: readonly string[]) =>
    during(async () => {
      if (await write(() => unacceptSources(draft, ids))) await load();
    });

  async function undo(): Promise<void> {
    const { ids } = state.accepted!;
    clearTimeout(timer);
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
    asked++;
    clearTimeout(timer);
    quiet();
  }
  return { state, views, running, problem, join, accept, unaccept, undo, saved, run, stop };
}

export const useSharedVerbatim = perDraft<VerbatimSource, ReturnType<typeof createShared>>(createShared);
