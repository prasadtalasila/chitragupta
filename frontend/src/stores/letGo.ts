import { watch } from "vue";

// Calls `gone` when the last answer held what is chosen and the new one does not. One that no answer held is left
// chosen, so its details can say why; null is no answer yet, and a failed read between two is passed over.
export function letGo(answer: () => ReadonlySet<string> | null, chosen: () => string | null, gone: () => void): void {
  let held: ReadonlySet<string> | null = null;
  watch(answer, (now) => {
    if (now === null) return;
    const one = chosen();
    if (one !== null && held?.has(one) && !now.has(one)) gone();
    held = now;
  });
}
