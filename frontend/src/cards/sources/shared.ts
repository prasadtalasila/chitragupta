import { defineStore } from "pinia";
import { computed, onBeforeUnmount, reactive, watch } from "vue";

import type { SourceCard, SourcesPayload } from "@/api/generated/review/sources";
import { loadProblem } from "@/api/problems";
import { acceptSources, getSources, unacceptSources } from "@/api/sources";
import type { Claim } from "@/cards/types";
import type { ClaimSpan } from "@/editor/tracked";
import { useConsoleStore } from "@/stores/console";

import { useOutsideChanges } from "./outside";
import { useSourceRuns } from "./runs";

// Where the cards' sentences are in the text a view shows: the editor's, or Read view's, which hands Rephrase to Edit.
// Each card type's rows are its own, under its name.
export interface Spans {
  track(owner: string, rows: readonly { id: string; line: number; span: ClaimSpan | null }[]): void;
  unsaved(owner: string, id: string): boolean;
  saved(owner: string, id: string): boolean;
  // False when the view no longer holds the sentence; Read view, which hands it on, cannot tell.
  selectClaim(owner: string, id: string): boolean | void;
  // Absent in Read view, which has no buffer to change.
  replaceClaim?(owner: string, id: string, match: string, text: string): boolean;
}

// One view of the draft's cards. `saves` moves on each save of the draft, `reads` each time the view holds the file
// on disk again. `claim`: a card Read view's Rephrase asked Edit view to select, once its cards are placed;
// `claimed` says it was taken. `outdated`: the cards were read from a newer file than the view shows. `eager`: the
// view is in sight and starts a provenance re-check when the report is not current; one out of sight only reads.
export interface SourcesSource {
  draft: string;
  editor: Spans | null;
  revision: number;
  saves: number;
  reads: number;
  enabled: boolean;
  // The fingerprint of the text the view last read from or saved to disk.
  expect: string;
  claim?: Claim | null;
  claimed?: () => void;
  outdated?: (fingerprint: string) => void;
  eager: boolean;
}

export interface Seeing {
  card: SourceCard;
  other: boolean;
  // The view that opened it, which alone draws it.
  by: symbol;
}

export interface Accepted {
  citekey: string;
  line: number;
  ids: string[];
}

const OFFLINE = "The server is not answering.";
const SHOWN = 5000;

// One card per citation and line: two sentences with the same words share a finding id.
export const keyOf = (card: SourceCard) => `${card.id}:${card.line}`;
export const SOURCES_NAME = "Sources";

// Each view places the cards against its own text: spans read from other text are placed nowhere, and every card
// is edited until they agree. `answered`: the cards were just read, so a view showing older text is told.
function place(view: SourcesSource, found: SourcesPayload, answered = false): void {
  if (!view.editor) return;
  const same = found.fingerprint === view.expect;
  view.editor.track(SOURCES_NAME, found.cards.map((card) => ({ id: keyOf(card), line: card.line, span: same ? card.span : null })));
  if (!same && answered) view.outdated?.(found.fingerprint);
}

function createShared(draft: string, enabled: boolean) {
  const runs = useSourceRuns();
  const views = new Set<SourcesSource>();
  const state = reactive({
    payload: null as SourcesPayload | null,
    busy: false,
    trouble: null as string | null,
    accepted: null as Accepted | null,
    seeing: null as Seeing | null,
  });
  let asked = 0;
  let loading = false;
  let timer: ReturnType<typeof setTimeout> | undefined;
  const checking = computed(() => Boolean(runs.checking[draft]));
  const running = computed(() => Boolean(runs.running[draft]));
  const problem = computed(() => state.trouble ?? runs.checkProblems[draft] ?? runs.problems[draft] ?? null);

  // `fresh`: the answer to a re-check, which is not asked for again however it reads. Only the latest answer is
  // kept, so an earlier one that arrives late never places cards.
  async function load(fresh = false): Promise<void> {
    const mine = ++asked;
    loading = true;
    try {
      const found = await getSources(draft);
      if (mine !== asked) return;
      views.forEach((view) => place(view, found, true));
      state.payload = found;
      state.trouble = null;
      if (found.provenance_report === "current") runs.checkProblems[draft] = null;
      if (found.recheck_running) {
        if (!checking.value) void follow("checking", (later) => !later.recheck_running, false);
      } else if (!fresh) nudge();
      if (found.support_running && !running.value) void follow("running", (later) => !later.support_running, true);
    } catch (error) {
      if (mine === asked) state.trouble = loadProblem(error, "list") ?? OFFLINE;
    } finally {
      if (mine === asked) loading = false;
    }
  }

  // Once a run an earlier page started has ended, the cards are read again; after a re-check, one is sent only if
  // the report is still not current.
  async function follow(flag: "checking" | "running", ended: (found: SourcesPayload) => boolean, fresh: boolean): Promise<void> {
    await runs.following(draft, flag, ended);
    await load(fresh);
  }

  // A re-check of a report that is not current, unless one is running or no view shown wants one.
  function nudge(): void {
    const eager = [...views].some((view) => view.eager);
    if (eager && state.payload!.provenance_report !== "current" && !checking.value) void runs.recheck(draft);
  }

  // A view that holds the file again: placed on the cards in hand, which are asked for again when they were read
  // from other text than it now shows.
  function join(view: SourcesSource): void {
    const found = state.payload;
    if (!found) {
      if (!loading) void load();
      return;
    }
    place(view, found);
    if (found.fingerprint !== view.expect) void load();
  }

  async function write(verb: string, send: () => Promise<object>): Promise<boolean> {
    state.busy = true;
    state.trouble = null;
    try {
      useConsoleStore().payload(await send());
      return true;
    } catch (error) {
      useConsoleStore().refused(verb, error);
      state.trouble = loadProblem(error, "list") ?? OFFLINE;
      return false;
    } finally {
      state.busy = false;
    }
  }

  async function accept(card: SourceCard): Promise<void> {
    const ids = card.agenda_ids.filter((id) => !card.accepted_ids.includes(id));
    if (!(await write("review agenda", () => acceptSources(draft, card.agenda_ids)))) return;
    clearTimeout(timer);
    state.accepted = { citekey: card.citekey, line: card.line, ids };
    timer = setTimeout(() => (state.accepted = null), SHOWN);
    await load(true);
  }

  async function unaccept(ids: readonly string[]): Promise<void> {
    if (await write("review agenda", () => unacceptSources(draft, ids))) await load(true);
  }

  async function undo(): Promise<void> {
    const { ids } = state.accepted!;
    clearTimeout(timer);
    state.accepted = null;
    await unaccept(ids);
  }

  function support(): void {
    const { support_modified, support_formats } = state.payload!;
    void runs.support(draft, support_modified, support_formats);
  }

  // A save moves the text the cards are placed against: an answer asked for before it is dropped.
  function saved(): void {
    asked++;
    void runs.recheck(draft);
  }

  watch(() => runs.finished[draft], () => enabled && void load(true));
  const quiet = useOutsideChanges({ draft, enabled }, ["provenance", "support"], () => void load());
  function stop(): void {
    asked++;
    clearTimeout(timer);
    quiet();
  }
  return { state, views, checking, running, problem, join, nudge, accept, unaccept, undo, support, saved, stop };
}

export type Shared = ReturnType<typeof createShared>;

const held = new Map<string, { shared: Shared; dispose: () => void; users: number }>();
let made = 0;

// One set of cards per draft, shared by every view of it: loads, writes and the outside-change watch happen once.
// A view that is not of the draft itself (a dossier file) gets a set of its own that never loads. Each set lives in
// a store of its own, whose scope outlives any one view and stops with the last.
export function useSharedSources(view: SourcesSource): Shared {
  const key = view.enabled ? view.draft : `${view.draft}\u0000${made++}`;
  let entry = held.get(key);
  if (!entry) {
    const store = defineStore(`source-cards:${key}`, () => {
      const shared = createShared(view.draft, view.enabled);
      return { shared: () => shared };
    })();
    // $dispose leaves the store's state behind: a dossier file's set, keyed once, would never be read again.
    const dispose = () => {
      store.$dispose();
      delete store._p.state.value[store.$id];
    };
    entry = { shared: store.shared(), dispose, users: 0 };
    held.set(key, entry);
  }
  const found = entry;
  found.users++;
  found.shared.views.add(view);
  onBeforeUnmount(() => {
    found.shared.views.delete(view);
    if (--found.users > 0) return;
    found.shared.stop();
    found.dispose();
    held.delete(key);
  });
  return found.shared;
}
