import { onBeforeUnmount, watch } from "vue";

import { DELAY } from "@/search/schedule";
import { useCitationsStore } from "@/stores/citations";

export interface Typed {
  // The filter's values as the boxes have them; null while they are not a filter.
  draft: () => string[] | null;
  held: () => readonly string[];
  send: (values: string[]) => void;
  // Sets the boxes from `held`.
  reset: () => void;
}

// Sends what is typed once the keys rest, or at once from `flush`; a change made elsewhere drops it instead.
export function useDelayed({ draft, held, send, reset }: Typed): { later(): void; flush(): void } {
  const citations = useCitationsStore();
  let timer: ReturnType<typeof setTimeout> | undefined;

  function drop(): void {
    clearTimeout(timer);
    timer = undefined;
    reset();
  }

  const same = () => JSON.stringify(draft()) === JSON.stringify(held());

  function now(): void {
    clearTimeout(timer);
    timer = undefined;
    const values = draft();
    if (values !== null && !same()) send(values);
  }

  function flush(): void {
    if (timer !== undefined) now();
  }

  watch(() => JSON.stringify(held()), () => {
    if (!same()) drop();
  }, { flush: "sync" });
  watch(() => citations.resets, drop, { flush: "sync" });
  onBeforeUnmount(flush);
  reset();
  return {
    later(): void {
      clearTimeout(timer);
      timer = setTimeout(now, DELAY);
    },
    flush,
  };
}
