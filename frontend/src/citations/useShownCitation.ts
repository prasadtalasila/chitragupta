import { nextTick, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import { useShown } from "@/corpus/shown";
import { withPaper } from "@/panes/usePopupPaper";
import { useCitationsStore } from "@/stores/citations";

import { toSettingsQuery } from "./query";

// The next answer that comes to the settings just changed; one that failed is followed by a try again.
function answered(): Promise<void> {
  const citations = useCitationsStore();
  return new Promise((resolve) => {
    const stop = watch(
      () => citations.shown.state,
      (state) => {
        if (state !== "ready") return;
        stop();
        resolve();
      },
    );
  });
}

// The network holds what is marked, and the core says whether the filters show it: the browser filters nothing.
export function useShownCitation() {
  const citations = useCitationsStore();
  const route = useRoute();
  const router = useRouter();
  const { onArrival, ...shown } = useShown(
    () => (citations.settings.sel !== null && citations.whole.value?.view === "network" && citations.whole.value.papers.some((one) => one.id === citations.settings.sel) ? citations.settings.sel : null),
    citations.select,
  );

  return {
    ...shown,
    onArrival: (act: () => void) => onArrival(() => citations.shown.state === "ready" && !citations.hidden, act),
    // An arrival is judged once, on its first answer: words typed to find a paper give way first, and a filter that still
    // hides it leaves the popup open. What the person sets after the arrival is theirs, so the settings it brought are kept.
    prepare(): void {
      const settings = () => JSON.stringify([citations.settings.filters, citations.settings.find]);
      let brought = settings();
      watch(shown.marked, (now) => now !== null && (brought = settings()), { immediate: true });
      const ours = () => settings() === brought;
      onArrival(
        () => citations.shown.state === "ready",
        async () => {
          if (!ours() || !citations.hidden) return;
          if (citations.settings.find !== "") {
            const asks = citations.settings.find.trim() !== "";
            citations.dropFind();
            brought = settings();
            // The address follows the settings after this tick, and what is written after that is the last word.
            await (asks ? answered() : nextTick());
          }
          if (shown.marked.value !== null && ours() && citations.hidden) {
            void router.replace({ path: route.path, query: withPaper(toSettingsQuery(citations.settings), route.query) });
          }
        },
        "hidden",
      );
    },
  };
}
