import { watch } from "vue";

import { useShown } from "@/corpus/shown";
import { useTopicsStore } from "@/stores/topics";

// A topic the graph does not hold cannot be marked, so its popup opens and says why.
export function useShownTopic() {
  const topics = useTopicsStore();
  const { onArrival, ...shown } = useShown(
    () => (topics.detail === "topic" && topics.whole.value?.topics.some((one) => one.label === topics.settings.sel) ? topics.settings.sel : null),
    topics.select,
  );
  const drawn = () => topics.settings.grouped || topics.around.value?.topics.some((one) => one.label === topics.settings.sel);
  const settled = () => topics.whole.state !== "loading" && topics.graph.state !== "loading" && topics.cut.state !== "loading" && topics.around.state !== "loading" && topics.near.state !== "loading";
  return {
    ...shown,
    onArrival: (act: () => void) => onArrival(() => settled() && (topics.showing !== "graph" || Boolean(drawn())), act),
    // The graph draws what surrounds a choice, so a topic sent to it is one unless it is drawn already. Once for each
    // arrival: what the person removes afterwards stays removed.
    prepare(): void {
      watch(
        () => [shown.marked.value, shown.here.value, topics.showing, topics.around.state] as const,
        ([marked, , showing, state]) => {
          if (marked === null || showing !== "graph" || (state !== "ready" && state !== "idle")) return;
          const arrival = shown.memo(() => ({ judged: false }));
          if (arrival.judged) return;
          arrival.judged = true;
          if (!drawn() && !topics.settings.pins.includes(marked)) topics.togglePin(marked);
        },
        { immediate: true, flush: "post" },
      );
    },
  };
}
