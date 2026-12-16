import { computed, type InjectionKey, onBeforeUnmount, reactive, toRefs, watch } from "vue";
import { useRouter } from "vue-router";

import type { SourceCard, SourcesPayload } from "@/api/generated/review/sources";
import { loadProblem } from "@/api/problems";
import { acceptSources, getSources, unacceptSources } from "@/api/sources";
import type { CardRow } from "@/cards/types";
import type { Editor } from "@/editor/codemirror";
import { useConsoleStore } from "@/stores/console";
import { usePaperStore } from "@/stores/paper";

import { useOutsideChanges } from "./outside";
import { useSourceRuns } from "./runs";

export type SourceState = SourceCard["state"];

export interface SourceRow extends CardRow {
  card: SourceCard;
  state: SourceState;
}

// `saves` moves on each save of the draft, `reads` each time the editor holds the file on disk again.
export interface SourcesSource {
  draft: string;
  editor: Editor | null;
  revision: number;
  saves: number;
  reads: number;
  enabled: boolean;
  // The fingerprint of the text the editor last read from or saved to disk.
  expect: string;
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
  const router = useRouter();
  const runs = useSourceRuns();
  const state = reactive({
    payload: null as SourcesPayload | null,
    asking: false,
    busy: false,
    trouble: null as string | null,
    accepted: null as Accepted | null,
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

  function seeSource(card: SourceCard, index = card.passage?.index ?? null): void {
    if (index !== null) usePaperStore().select(card.citekey, index);
    void router.push(`/paper/${card.citekey}`);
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
  return reactive({ ...toRefs(state), checking, running, problem, unsaved, rows, seeSource, accept, unaccept, undo, support, rephrase });
}

export type SourcesContext = ReturnType<typeof sourcesContext>;
export const SOURCES: InjectionKey<SourcesContext> = Symbol("source cards");
