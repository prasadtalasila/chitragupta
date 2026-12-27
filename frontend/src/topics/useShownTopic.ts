import { useShown } from "@/corpus/shown";
import { useTopicsStore } from "@/stores/topics";

// A topic the graph does not hold cannot be marked, so its popup opens and says why.
export function useShownTopic() {
  const topics = useTopicsStore();
  const { onArrival, ...shown } = useShown(
    () => (topics.detail === "topic" && topics.graph.value?.topics.some((one) => one.label === topics.settings.sel) ? topics.settings.sel : null),
    topics.select,
  );
  return { ...shown, onArrival: (act: () => void) => onArrival(() => topics.graph.state !== "loading" && topics.cut.state !== "loading", act) };
}
