import { watch } from "vue";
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
    // hides it leaves the popup open. What the person does after that is theirs.
    prepare(): void {
      onArrival(
        () => citations.shown.state === "ready",
        async () => {
          if (!citations.hidden) return;
          if (citations.settings.find !== "") {
            citations.dropFind();
            await answered();
          }
          if (shown.marked.value !== null && citations.settings.find === "" && citations.hidden) {
            void router.replace({ path: route.path, query: withPaper(toSettingsQuery(citations.settings), route.query) });
          }
        },
        "hidden",
      );
    },
  };
}
