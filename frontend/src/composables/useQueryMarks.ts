import { onBeforeUnmount, watch } from "vue";
import { useRoute } from "vue-router";

import { searchCorpus } from "@/api/corpus";
import { useMarksStore } from "@/stores/marks";

// A paper opened from a keyword query names it as `mark`: the core says which words it searched for, added ones
// included, and any other paper or screen clears them.
export function useQueryMarks(): void {
  const route = useRoute();
  const marks = useMarksStore();
  let latest = 0;

  watch(
    () => [route.params.citekey, route.query.mark] as const,
    async ([, query]) => {
      latest += 1;
      const mine = latest;
      marks.clear();
      if (typeof query !== "string" || !query) return;
      try {
        const { terms } = await searchCorpus({ q: query, k: 1, chars: 1 });
        if (mine === latest) marks.show(terms);
      } catch {
        // The paper is readable without its marks.
      }
    },
    { immediate: true },
  );
  onBeforeUnmount(() => {
    latest += 1;
    marks.clear();
  });
}
