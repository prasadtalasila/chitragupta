import { computed, ref, shallowRef, watch } from "vue";

type Loaded = typeof import("@/cards/rewrite/bar");

// The selection bar's rewrite part, loaded with its actions once Edit view is wanted. A bar already open would push
// its buttons from under the pointer as they arrived, so it waits for `settled`: both here, failed, or not come within
// LATE_MS. `chosen`: words are selected in the editor.
const LATE_MS = 5000;

export function useRewritePart(wanted: () => boolean, chosen: () => boolean) {
  const loaded = shallowRef<Loaded | null>(null);
  const settled = ref(false);

  // Never fails: what is not there is left out of the bar.
  async function settle(work: () => Promise<void>): Promise<void> {
    settled.value = false;
    const late = setTimeout(() => (settled.value = true), LATE_MS);
    await work().catch(() => undefined);
    clearTimeout(late);
    settled.value = true;
  }
  const read = () => settle(() => loaded.value!.readActions());

  let started = false;
  watch(
    wanted,
    (now) => {
      if (!now || started) return;
      started = true;
      void settle(async () => {
        loaded.value = await import("@/cards/rewrite/bar");
        await loaded.value.readActions();
      });
    },
    { immediate: true },
  );

  // Actions that could not be read are asked for again between two bars, never while one is open.
  watch(chosen, (now) => {
    if (!now && settled.value && loaded.value?.noActions()) void read();
  });

  return { settled, part: computed(() => loaded.value?.RewriteBar ?? null) };
}
