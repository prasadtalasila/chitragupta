import { useEventListener } from "@vueuse/core";
import { computed, watch } from "vue";

import { useAgentStore } from "@/stores/agent";

export const EVERY = 30_000;

// Looks once more when a file may have changed without this page, by the agent, another editor or a command: when the
// window comes back, every 30 s while the page is shown, and at the end of each agent turn. The caller's scope stops
// the listeners; the returned function stops the timer.
export function useLookAgain(look: () => unknown): () => void {
  const agent = useAgentStore();
  useEventListener(window, "focus", () => void look());
  // Not vueuse's useIntervalFn: every vueuse function the app uses ships in the initial bundle.
  const timer = setInterval(() => document.visibilityState === "visible" && void look(), EVERY);
  const ends = computed(() => agent.items.filter((item) => item.kind === "end").length);
  watch(ends, () => void look());
  return () => clearInterval(timer);
}
