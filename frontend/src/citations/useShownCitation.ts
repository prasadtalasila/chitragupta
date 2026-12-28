import { watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import { useShown } from "@/corpus/shown";
import { withPaper } from "@/panes/usePopupPaper";
import { useCitationsStore } from "@/stores/citations";

import { toSettingsQuery } from "./query";

// What an arrival has got to: waiting for its first answer, find text cleared and waiting for the next, or done.
interface Arrival {
  brought: string;
  phase: "asked" | "cleared" | "settled";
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
  const settings = () => JSON.stringify([citations.settings.filters, citations.settings.find]);

  // The arrival's state is kept with the arrival, so a view mounted at another width carries it on.
  function judge(): void {
    if (shown.marked.value === null) return;
    const arrival = shown.memo<Arrival>(() => ({ brought: settings(), phase: "asked" }));
    if (arrival.phase === "settled") return;
    if (citations.drawing) {
      // The graph draws what surrounds a choice, so a paper sent to it is one unless it is drawn already.
      if (citations.settings.around.length && citations.graph.state !== "ready") return;
      arrival.phase = "settled";
      if (!citations.settings.around.length || citations.hidden) citations.addAround(citations.settings.sel!);
      return;
    }
    if (citations.shown.state !== "ready") return;
    if (settings() !== arrival.brought || !citations.hidden) {
      arrival.phase = "settled";
      return;
    }
    if (arrival.phase === "asked" && citations.settings.find !== "") {
      citations.dropFind();
      Object.assign(arrival, { brought: settings(), phase: "cleared" });
      return;
    }
    arrival.phase = "settled";
    void router.replace({ path: route.path, query: withPaper(toSettingsQuery(citations.settings), route.query) });
  }

  return {
    ...shown,
    onArrival: (act: () => void) => onArrival(() => (citations.drawing ? citations.graph : citations.shown).state === "ready" && !citations.hidden, act),
    // Judged once, on the first answer: words typed to find a paper give way first, and a filter that still hides it
    // leaves the popup open. What the person sets after the arrival is theirs.
    prepare(): void {
      watch(() => [shown.marked.value, shown.here.value, citations.shown.state, citations.graph.state, citations.hidden, settings()], judge, { immediate: true, flush: "post" });
    },
  };
}
