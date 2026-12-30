import { type InjectionKey, reactive, toRefs, watch } from "vue";

import type { UncitedCard } from "@/api/generated/review/uncited-cards";
import { useClaims } from "@/cards/claimed";
import { useFindSource } from "@/cards/findSource";
import { settledBy } from "@/cards/settled";
import type { CardRow } from "@/cards/types";

import { keyOf, UNCITED_NAME, type UncitedSource, useSharedUncited } from "./shared";

export { keyOf, UNCITED_NAME, type UncitedSource } from "./shared";

export type UncitedState = UncitedCard["state"];

export interface UncitedRow extends CardRow {
  card: UncitedCard;
  state: UncitedState;
  edited: boolean;
}

export function uncitedContext(source: UncitedSource) {
  const shared = useSharedUncited(source);
  const finder = useFindSource(() => shared.state.payload!.latex);

  // Edited since the cards were placed: not yet saved, or saved and not yet read again.
  const settled = (card: UncitedCard) => settledBy(source.editor!.unsaved(UNCITED_NAME, keyOf(card)), source.editor!.saved(UNCITED_NAME, keyOf(card)));
  const edited = (card: UncitedCard) => settled(card) !== null;
  const rows = () => {
    void source.revision;
    if (!source.editor) return [];
    return (shared.state.payload?.cards ?? []).map((card) => ({ card, edited: edited(card), settled: settled(card) }));
  };

  watch(() => source.enabled && source.reads, (reads) => reads && shared.join(source), { immediate: true });
  watch(() => source.saves, shared.saved);
  watch(() => source.eager, (eager) => eager && shared.state.payload && shared.nudge());

  const editHere = (card: UncitedCard) => source.editor!.selectClaim(UNCITED_NAME, keyOf(card));
  useClaims(source, { owner: UNCITED_NAME, keyOf, payload: () => shared.state.payload, edited, take: editHere });
  const { refiling, failed, problem, ready, accept, unaccept, undo, retry } = shared;
  return reactive({ ...toRefs(shared.state), finder, refiling, failed, problem, ready, retry, rows, find: (card: UncitedCard) => finder.find(keyOf(card), card.sentence), accept, unaccept, undo, editHere });
}

export type UncitedContext = ReturnType<typeof uncitedContext>;
export const UNCITED: InjectionKey<UncitedContext> = Symbol("uncited cards");
