import { computed, reactive, watch } from "vue";

import type { SourceCard, SourcesPayload } from "@/api/generated/review/sources";
import { loadProblem } from "@/api/problems";
import { acceptSources, getSources, unacceptSources } from "@/api/sources";
import { perDraft } from "@/cards/perDraft";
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

// A paper opened with no card's evidence, and why it starts at its beginning.
export interface Bare {
  citekey: string;
  reason: string;
  by: symbol;
}

export interface Accepted {
  citekey: string;
  line: number;
  ids: string[];
}

const OFFLINE = "The server is not answering.";
const SHOWN = 5000;

export const keyOf = (card: SourceCard) => card.key;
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
    bare: null as Bare | null,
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
      if (found.fingerprint !== runs.checked[draft]) runs.checked[draft] = null;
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

  // A re-check of a report that is missing, or stale and not re-checked for this text yet, unless one is running or
  // no view shown wants one.
  function nudge(): void {
    const eager = [...views].some((view) => view.eager);
    const { provenance_report, fingerprint } = state.payload!;
    const wanted = provenance_report === "missing" || (provenance_report === "stale" && runs.checked[draft] !== fingerprint);
    if (eager && wanted && !checking.value) void runs.recheck(draft, fingerprint);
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

  function hold(): void {
    timer = setTimeout(() => (state.accepted = null), SHOWN);
  }

  async function accept(card: SourceCard): Promise<void> {
    const ids = card.agenda_ids.filter((id) => !card.accepted_ids.includes(id));
    if (!(await write("review agenda", () => acceptSources(draft, card.agenda_ids)))) return;
    clearTimeout(timer);
    state.accepted = { citekey: card.citekey, line: card.line, ids };
    hold();
    await load(true);
  }

  async function unaccept(ids: readonly string[]): Promise<void> {
    if (!(await write("review agenda", () => unacceptSources(draft, ids)))) return;
    if (state.accepted?.ids.every((id) => ids.includes(id))) state.accepted = null;
    await load(true);
  }

  async function undo(): Promise<void> {
    clearTimeout(timer);
    await unaccept(state.accepted!.ids);
    if (state.accepted) hold();
  }

  function dismiss(): void {
    state.trouble = null;
    runs.dismiss(draft);
  }

  function support(): void {
    const { support_modified, support_formats } = state.payload!;
    void runs.support(draft, support_modified, support_formats);
  }

  // A save moves the text the cards are placed against: an answer asked for before it is dropped.
  function saved(fingerprint: string): void {
    asked++;
    void runs.recheck(draft, fingerprint);
  }

  watch(() => runs.finished[draft], () => enabled && void load(true));
  const quiet = useOutsideChanges({ draft, enabled }, ["provenance", "support"], () => void load());
  function stop(): void {
    asked++;
    clearTimeout(timer);
    quiet();
  }
  return { state, views, checking, running, problem, join, nudge, accept, unaccept, undo, dismiss, support, saved, stop };
}

export const useSharedSources = perDraft<SourcesSource, ReturnType<typeof createShared>>(createShared);
