import { type InjectionKey, nextTick, reactive, toRefs, watch } from "vue";

import type { VerbatimCard } from "@/api/generated/review/verbatim-cards";
import { settledBy } from "@/cards/settled";
import type { CardRow } from "@/cards/types";

import { keyOf, sameAs, useSharedVerbatim, VERBATIM_NAME, type VerbatimSource } from "./shared";

export { keyOf, VERBATIM_NAME, type VerbatimSource } from "./shared";

export interface VerbatimRow extends CardRow {
  card: VerbatimCard;
  edited: boolean;
}

export const MOVED = "The passage no longer reads as it did; nothing was changed.";

// All a claim Read view handed on says of its passage is its key.
export const ELSEWHERE = "The passage is no longer at that line; find it in the cards.";
export const GONE = "The passage changed; there is nothing to rephrase.";

export function verbatimContext(source: VerbatimSource) {
  const shared = useSharedVerbatim(source);
  // `unquoted`: the card whose words had changed under its Quote it, by key.
  const own = reactive({ asking: false, seeing: null as VerbatimCard | null, unquoted: null as string | null });

  // Edited since the cards were placed: not yet saved, or saved and not yet read again.
  const settled = (card: VerbatimCard) => settledBy(source.editor!.unsaved(VERBATIM_NAME, keyOf(card)), source.editor!.saved(VERBATIM_NAME, keyOf(card)));
  const edited = (card: VerbatimCard) => settled(card) !== null;
  const rows = () => {
    void source.revision;
    if (!source.editor) return [];
    return (shared.state.payload?.cards ?? []).map((card) => ({ card, edited: edited(card), settled: settled(card) }));
  };

  // Read view shows the saved text, which holds no unsaved edit.
  const quotes = () => Boolean(source.editor?.replaceClaim);
  function quote(card: VerbatimCard): void {
    const { match, text } = card.quote!;
    own.unquoted = source.editor!.replaceClaim!(VERBATIM_NAME, keyOf(card), match, text) ? null : keyOf(card);
  }
  function says(card: VerbatimCard): string | null {
    if (shared.state.held?.key === keyOf(card)) return shared.state.held.says;
    return own.unquoted === keyOf(card) ? MOVED : null;
  }
  function run(): void {
    own.asking = false;
    shared.run();
  }

  watch(() => shared.state.payload, () => (own.unquoted = null));
  watch(() => source.enabled && source.reads, (reads) => reads && shared.join(source), { immediate: true });
  watch(() => source.saves, () => shared.saved(source.expect));

  // The very card while it is among the ones shown, or a failed read left none; one an overlay held through a later
  // read, wherever it is by then.
  function rephrase(card: VerbatimCard): void {
    const cards = shared.state.payload?.cards ?? [card];
    const now = cards.includes(card) ? card : sameAs(card, cards);
    if (now) source.editor!.selectClaim(VERBATIM_NAME, keyOf(now));
    else shared.state.trouble = GONE;
  }
  // Read view's Rephrase, taken once the editor holds the file and is shown; another type's claim is its own.
  watch(
    () => source.claim?.type === VERBATIM_NAME && source.reads && shared.state.payload,
    (ready) => {
      if (!ready) return;
      const card = ready.cards.find((one) => keyOf(one) === source.claim!.id);
      source.claimed!();
      if (!card) shared.state.trouble = ELSEWHERE;
      else if (!edited(card)) void nextTick(() => rephrase(card));
    },
    { flush: "post" },
  );
  const { running, problem, accept, unaccept, undo, dismiss } = shared;
  return reactive({ ...toRefs(shared.state), ...toRefs(own), running, problem, rows, quotes, quote, says, accept, unaccept, undo, dismiss, run, rephrase });
}

export type VerbatimContext = ReturnType<typeof verbatimContext>;
export const VERBATIM: InjectionKey<VerbatimContext> = Symbol("verbatim cards");
