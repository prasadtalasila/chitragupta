import { computed, ref, shallowRef, watch } from "vue";

type Loaded = typeof import("@/cards/rewrite/bar");

// The selection bar's rewrite part, loaded with its actions once Edit view is wanted. A bar already open would push
// its buttons from under the pointer as they arrived, so it waits for `settled`: both here, or failed. `chosen`:
// words are selected in the editor.
export function useRewritePart(wanted: () => boolean, chosen: () => boolean) {
  const loaded = shallowRef<Loaded | null>(null);
  const settled = ref(false);

  async function read(): Promise<void> {
    settled.value = false;
    await loaded.value!.readActions();
    settled.value = true;
  }

  let started = false;
  watch(
    wanted,
    async (now) => {
      if (!now || started) return;
      started = true;
      try {
        loaded.value = await import("@/cards/rewrite/bar");
        await read();
      } catch {
        settled.value = true;
      }
    },
    { immediate: true },
  );

  // Actions that could not be read are asked for again between two bars, never while one is open.
  watch(chosen, (now) => {
    if (!now && settled.value && loaded.value?.noActions()) void read();
  });

  return { settled, part: computed(() => loaded.value?.RewriteBar ?? null) };
}
