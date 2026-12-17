import { type InjectionKey, nextTick, reactive, toRefs, watch } from "vue";

import type { SearchHit } from "@/api/generated/draft/retrieve/search";
import type { UncitedCard } from "@/api/generated/review/uncited-cards";
import { loadProblem } from "@/api/problems";
import { searchPassages } from "@/api/uncited";
import type { CardRow } from "@/cards/types";

import { keyOf, UNCITED_NAME, type UncitedSource, useSharedUncited } from "./shared";

export { keyOf, UNCITED_NAME, type UncitedSource } from "./shared";

export type UncitedState = UncitedCard["state"];

export interface UncitedRow extends CardRow {
  card: UncitedCard;
  state: UncitedState;
  edited: boolean;
}

// A row's Find a source: null hits while the search runs.
export interface Found {
  hits: SearchHit[] | null;
  problem: string | null;
}

const OFFLINE = "The server is not answering.";

export function uncitedContext(source: UncitedSource) {
  const shared = useSharedUncited(source);
  const own = reactive({ found: {} as Record<string, Found>, copied: null as string | null, copyProblem: null as string | null });

  // Edited since the cards were placed: not yet saved, or saved and not yet read again.
  const edited = (card: UncitedCard) => source.editor!.unsaved(UNCITED_NAME, keyOf(card)) || source.editor!.saved(UNCITED_NAME, keyOf(card));
  const rows = () => {
    void source.revision;
    if (!source.editor) return [];
    return (shared.state.payload?.cards ?? []).map((card) => ({ card, edited: edited(card) }));
  };

  // The sentence alone, through the read-only search: nothing is logged and every key offered is the ledger's.
  async function find(card: UncitedCard): Promise<void> {
    const key = keyOf(card);
    own.found[key] = { hits: null, problem: null };
    try {
      own.found[key] = { hits: (await searchPassages(card.sentence)).results, problem: null };
    } catch (error) {
      own.found[key] = { hits: [], problem: loadProblem(error, "list") ?? OFFLINE };
    }
  }

  const citation = (citekey: string) => (shared.state.payload!.latex ? `\\citep{${citekey}}` : `[@${citekey}]`);
  async function copy(citekey: string): Promise<void> {
    own.copyProblem = null;
    try {
      await navigator.clipboard.writeText(citation(citekey));
      own.copied = citekey;
    } catch {
      own.copied = null;
      own.copyProblem = `The browser would not copy to the clipboard: copy ${citation(citekey)} by hand.`;
    }
  }

  watch(() => source.enabled && source.reads, (reads) => reads && shared.join(source), { immediate: true });
  watch(() => source.saves, shared.saved);
  watch(() => source.eager, (eager) => eager && shared.state.payload && shared.nudge());

  const editHere = (card: UncitedCard) => source.editor!.selectClaim(UNCITED_NAME, keyOf(card));
  // Read view's Edit here, taken once the editor holds the file and is shown; another type's claim is its own.
  watch(
    () => source.claim?.type === UNCITED_NAME && source.reads && shared.state.payload,
    (ready) => {
      if (!ready) return;
      const card = ready.cards.find((one) => keyOf(one) === source.claim!.id);
      source.claimed!();
      if (card && !edited(card)) void nextTick(() => editHere(card));
    },
    { flush: "post" },
  );
  const { refiling, failed, problem, ready, accept, unaccept, undo, retry } = shared;
  return reactive({ ...toRefs(shared.state), ...toRefs(own), refiling, failed, problem, ready, retry, rows, find, citation, copy, accept, unaccept, undo, editHere });
}

export type UncitedContext = ReturnType<typeof uncitedContext>;
export const UNCITED: InjectionKey<UncitedContext> = Symbol("uncited cards");
