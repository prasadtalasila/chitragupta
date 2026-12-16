import { type InjectionKey, reactive, watch } from "vue";
import { useRouter } from "vue-router";

import type { SourceCard, SourcesPayload } from "@/api/generated/review/sources";
import { loadProblem } from "@/api/problems";
import { acceptSources, getSources, recheckSources, runSupport, unacceptSources } from "@/api/sources";
import type { CardRow } from "@/cards/types";
import type { Editor } from "@/editor/codemirror";
import { useConsoleStore } from "@/stores/console";
import { useLandingStore } from "@/stores/landing";
import { usePaperStore } from "@/stores/paper";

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
  const landing = useLandingStore();
  const state = reactive({
    payload: null as SourcesPayload | null,
    checking: false,
    running: false,
    asking: false,
    busy: false,
    problem: null as string | null,
    accepted: null as Accepted | null,
  });
  let again = false;
  let timer: ReturnType<typeof setTimeout> | undefined;

  const failed = (error: unknown) => (state.problem = loadProblem(error, "list") ?? OFFLINE);

  // `fresh`: the answer to a re-check, which is not asked for again however it reads.
  async function load(fresh = false): Promise<void> {
    try {
      const found = await getSources(source.draft);
      source.editor!.track(found.cards.map((card) => ({ id: keyOf(card), line: card.line })));
      state.payload = found;
      if (!fresh && found.provenance_report !== "current") void recheck();
    } catch (error) {
      failed(error);
    }
  }

  // Never awaited by a save; one asked for while one runs follows it.
  async function recheck(): Promise<void> {
    if (state.checking) {
      again = true;
      return;
    }
    state.checking = true;
    state.problem = null;
    try {
      await recheckSources(source.draft);
    } catch (error) {
      failed(error);
    }
    state.checking = false;
    await load(true);
    if (again) {
      again = false;
      await recheck();
    }
  }

  const edited = (card: SourceCard) => card.state === "edited" || source.editor!.edited(keyOf(card));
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
    state.problem = null;
    try {
      useConsoleStore().payload(await send());
      return true;
    } catch (error) {
      useConsoleStore().refused(verb, error);
      failed(error);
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

  async function support(): Promise<void> {
    state.asking = false;
    state.running = true;
    state.problem = null;
    try {
      await runSupport(source.draft);
    } catch (error) {
      failed(error);
    }
    state.running = false;
    await load(true);
  }

  watch(() => source.enabled && source.reads, (reads) => reads && void load(), { immediate: true });
  watch(() => source.saves, () => source.enabled && void recheck());
  // #1452's staleness check read the index again and this draft's count moved: the file may have changed on disk.
  watch(
    () => JSON.stringify(landing.reviews?.[source.draft] ?? null),
    () => source.enabled && state.payload && void load(),
  );

  const rephrase = (card: SourceCard) => source.editor!.selectClaim(keyOf(card), card.claim);
  return Object.assign(state, { rows, seeSource, accept, unaccept, undo, support, rephrase });
}

export type SourcesContext = ReturnType<typeof sourcesContext>;
export const SOURCES: InjectionKey<SourcesContext> = Symbol("source cards");
