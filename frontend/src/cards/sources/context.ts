import { type InjectionKey, reactive, toRefs, watch } from "vue";

import type { SourceCard } from "@/api/generated/review/sources";
import { useClaims } from "@/cards/claimed";
import { EDITED } from "@/cards/settled";
import type { CardRow } from "@/cards/types";

import { keyOf, SOURCES_NAME, type SourcesSource, useSharedSources } from "./shared";

export { keyOf, SOURCES_NAME, type Seeing, type SourcesSource } from "./shared";

export type SourceState = SourceCard["state"];

export interface SourceRow extends CardRow {
  card: SourceCard;
  state: SourceState;
}

// All a claim Read view handed on says of its sentence is its key.
export const ELSEWHERE = "The sentence is no longer at that line; find it in the cards.";
export const GONE = "The sentence changed; there is nothing to rephrase.";
export const OUT_OF_DATE = "the shown text is out of date · reloading…";

// One view's cards: the draft's shared set, placed against this view's own text.
export function sourcesContext(source: SourcesSource) {
  const shared = useSharedSources(source);
  const own = reactive({ asking: false });
  const view = Symbol("view");

  // Edited in the buffer since the last save, or before it and not checked since.
  const unsaved = (card: SourceCard) => source.editor!.unsaved(SOURCES_NAME, keyOf(card));
  const edited = (card: SourceCard) => card.state === "edited" || unsaved(card) || source.editor!.saved(SOURCES_NAME, keyOf(card));
  // None until the view has its text: an editor still loading has nothing to place them on.
  const rows = () => {
    void source.revision;
    if (!source.editor) return [];
    return (shared.state.payload?.cards ?? []).map((card) => ({ card, state: edited(card) ? ("edited" as const) : card.state, settled: edited(card) ? (unsaved(card) ? EDITED : says(card)) : null }));
  };
  function says(card: SourceCard): string {
    if (source.outdated && source.editor!.saved(SOURCES_NAME, keyOf(card))) return OUT_OF_DATE;
    return shared.checking.value && !unsaved(card) ? "changed since the last check · re-checking…" : "edited, re-checks after save";
  }

  // `other`: the passage support scored, when it is not the one shown.
  const seeSource = (card: SourceCard, other = false) => (shared.state.seeing = { card, other, by: view });
  function support(): void {
    own.asking = false;
    shared.support();
  }

  watch(() => source.enabled && source.reads, (reads) => reads && shared.join(source), { immediate: true });
  watch(() => source.saves, () => shared.saved(source.expect));
  watch(() => source.eager, (eager) => eager && shared.state.payload && shared.nudge());

  // Read view, which hands the claim on, cannot tell whether the sentence is still there.
  function rephrase(card: SourceCard): void {
    if (source.editor!.selectClaim(SOURCES_NAME, keyOf(card)) === false) shared.state.trouble = GONE;
  }
  useClaims(source, { owner: SOURCES_NAME, keyOf, payload: () => shared.state.payload, edited, take: rephrase, lost: () => void (shared.state.trouble = ELSEWHERE) });
  const { halt, checking, running, problem, accept, unaccept, undo, dismiss, want } = shared;
  return reactive({ ...toRefs(shared.state), ...toRefs(own), source, view, checking, running, problem, unsaved, rows, says, seeSource, accept, unaccept, undo, dismiss, support, rephrase, want, halt });
}

export type SourcesContext = ReturnType<typeof sourcesContext>;
export const SOURCES: InjectionKey<SourcesContext> = Symbol("source cards");
