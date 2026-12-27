import { nextTick, watch } from "vue";

import type { Loaded } from "./loaded";

// Calls `gone` when an answer that stood with the choice held it and the next one does not. Null is no answer yet, and
// a failed read between two is passed over. A choice adopted from an address is no such loss, whatever stood before
// it: after `adopted`, only the answer to the address's own settings counts as standing.
export function letGo<T>(from: Loaded<T>, held: (value: T) => ReadonlySet<string> | null, chosen: () => string | null, gone: () => void): { adopted(): void } {
  let stood: ReadonlySet<string> | null = null;
  let waiting = false;
  const now = () => (from.value === null ? null : held(from.value));

  function settle(): void {
    if (!waiting || from.state === "loading") return;
    waiting = false;
    stood = now();
  }

  watch(now, (found) => {
    if (found === null || waiting) return;
    const one = chosen();
    if (one !== null && stood?.has(one) && !found.has(one)) gone();
    stood = found;
  });
  watch(() => from.state, settle);

  return {
    adopted(): void {
      waiting = true;
      // By then the new settings have asked what they need.
      void nextTick(settle);
    },
  };
}
