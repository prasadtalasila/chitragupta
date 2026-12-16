import { computed, type InjectionKey, nextTick, onBeforeUnmount, reactive, toRefs, watch } from "vue";

import type { SourceCard, SourcesPayload } from "@/api/generated/review/sources";
import { loadProblem } from "@/api/problems";
import { acceptSources, getSources, unacceptSources } from "@/api/sources";
import type { CardRow } from "@/cards/types";
import type { ClaimSpan } from "@/editor/tracked";
import { useConsoleStore } from "@/stores/console";

import { useOutsideChanges } from "./outside";
import { useSourceRuns } from "./runs";

export type SourceState = SourceCard["state"];

export interface SourceRow extends CardRow {
  card: SourceCard;
  state: SourceState;
}

// Where the cards' sentences are in the text a view shows: the editor's, or Read view's, which hands Rephrase to Edit.
export interface Spans {
  track(rows: readonly { id: string; line: number; span: ClaimSpan | null }[]): void;
  unsaved(id: string): boolean;
  saved(id: string): boolean;
  selectClaim(id: string): void;
}

// `saves` moves on each save of the draft, `reads` each time the view holds the file on disk again. `claim`: a card
// Read view's Rephrase asked Edit view to select, once its cards are placed; `claimed` says it was taken.
export interface SourcesSource {
  draft: string;
  editor: Spans | null;
  revision: number;
  saves: number;
  reads: number;
  enabled: boolean;
  // The fingerprint of the text the view last read from or saved to disk.
  expect: string;
  claim?: string | null;
  claimed?: () => void;
}

export interface Seeing {
  card: SourceCard;
  other: boolean;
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

export function sourcesContext(source: SourcesSource) {
  const runs = useSourceRuns();
  const state = reactive({
    payload: null as SourcesPayload | null,
    asking: false,
    busy: false,
    trouble: null as string | null,
    accepted: null as Accepted | null,
    seeing: null as Seeing | null,
  });
  let asked = 0;
  let timer: ReturnType<typeof setTimeout> | undefined;
  const checking = computed(() => Boolean(runs.checking[source.draft]));
  const running = computed(() => Boolean(runs.running[source.draft]));
  const problem = computed(() => state.trouble ?? runs.checkProblems[source.draft] ?? runs.problems[source.draft] ?? null);

  // `fresh`: the answer to a re-check, which is not asked for again however it reads. Only the latest answer is
  // kept, so an earlier one that arrives late never places cards.
  async function load(fresh = false): Promise<void> {
    const mine = ++asked;
    try {
      const found = await getSources(source.draft);
      if (mine !== asked || !source.editor) return;
      // Spans read from other text than the editor's are placed nowhere: every card is edited until they agree.
      const same = found.fingerprint === source.expect;
      source.editor.track(found.cards.map((card) => ({ id: keyOf(card), line: card.line, span: same ? card.span : null })));
      state.payload = found;
      state.trouble = null;
      if (found.provenance_report === "current") runs.checkProblems[source.draft] = null;
      if (!fresh && found.provenance_report !== "current" && !checking.value) void runs.recheck(source.draft);
    } catch (error) {
      if (mine === asked) state.trouble = loadProblem(error, "list") ?? OFFLINE;
    }
  }

  // Edited in the buffer since the last save, or before it and not checked since.
  const unsaved = (card: SourceCard) => source.editor!.unsaved(keyOf(card));
  const edited = (card: SourceCard) => card.state === "edited" || unsaved(card) || source.editor!.saved(keyOf(card));
  const rows = () => {
    void source.revision;
    return (state.payload?.cards ?? []).map((card) => ({ card, state: edited(card) ? ("edited" as const) : card.state }));
  };

  // `other`: the passage support scored, when it is not the one shown.
  function seeSource(card: SourceCard, other = false): void {
    state.seeing = { card, other };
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
    if (!(await write("review agenda", () => acceptSources(source.draft, card.agenda_ids)))) return;
    clearTimeout(timer);
    state.accepted = { citekey: card.citekey, line: card.line, ids };
    timer = setTimeout(() => (state.accepted = null), SHOWN);
    await load(true);
  }

  async function unaccept(ids: readonly string[]): Promise<void> {
    if (await write("review agenda", () => unacceptSources(source.draft, ids))) await load(true);
  }

  async function undo(): Promise<void> {
    const { ids } = state.accepted!;
    clearTimeout(timer);
    state.accepted = null;
    await unaccept(ids);
  }

  function support(): void {
    state.asking = false;
    const { support_modified, support_formats } = state.payload!;
    void runs.support(source.draft, support_modified, support_formats);
  }

  watch(() => source.enabled && source.reads, (reads) => reads && void load(), { immediate: true });
  // A save of the draft (never of a dossier file) moves the text the cards are placed against: an answer asked
  // for before it is dropped.
  watch(
    () => source.saves,
    () => {
      asked++;
      void runs.recheck(source.draft);
    },
  );
  onBeforeUnmount(() => asked++);
  watch(() => runs.finished[source.draft], () => source.enabled && void load(true));
  useOutsideChanges(source, () => void load());

  const rephrase = (card: SourceCard) => source.editor!.selectClaim(keyOf(card));
  // Selected once the flush that shows Edit view is done: a hidden editor cannot take focus.
  watch(
    () => source.claim && state.payload,
    (ready) => {
      if (!ready) return;
      const card = ready.cards.find((one) => keyOf(one) === source.claim);
      source.claimed!();
      if (card && !edited(card)) void nextTick(() => rephrase(card));
    },
    { flush: "post" },
  );
  return reactive({ ...toRefs(state), checking, running, problem, unsaved, rows, seeSource, accept, unaccept, undo, support, rephrase });
}

export type SourcesContext = ReturnType<typeof sourcesContext>;
export const SOURCES: InjectionKey<SourcesContext> = Symbol("source cards");
