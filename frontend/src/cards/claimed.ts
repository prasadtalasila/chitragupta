import { nextTick, watch } from "vue";

import type { CardSource } from "./placed";

interface Claims<C> {
  owner: string;
  keyOf(card: C): string;
  payload(): { cards: readonly C[] } | null;
  edited(card: C): boolean;
  take(card: C): void;
  // The cards read since no longer hold it.
  lost?(): void;
}

// A card Read view handed on, taken once the editor holds the file and the flush that shows Edit view is done: a hidden
// editor cannot take focus. Another type's claim is that type's to take.
export function useClaims<C>(source: Pick<CardSource, "claim" | "claimed" | "reads">, { owner, keyOf, payload, edited, take, lost }: Claims<C>): void {
  watch(
    () => source.claim?.type === owner && source.reads && payload(),
    (ready) => {
      if (!ready) return;
      const card = ready.cards.find((one) => keyOf(one) === source.claim!.id);
      source.claimed!();
      if (!card) lost?.();
      else if (!edited(card)) void nextTick(() => take(card));
    },
    { flush: "post" },
  );
}
