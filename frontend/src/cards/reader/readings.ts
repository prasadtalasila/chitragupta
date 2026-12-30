import { computed } from "vue";

import { useAgentStore } from "@/stores/agent";

// The readings of a draft. One under way shows only while the page hears from the agent.
export function useReadings(draft: () => string) {
  const agent = useAgentStore();
  const heard = computed(() => agent.view === "conversation" || agent.view === "empty");
  return computed(() => Object.values(agent.readings).filter((one) => one.draft === draft() && (heard.value || one.says !== null)));
}
