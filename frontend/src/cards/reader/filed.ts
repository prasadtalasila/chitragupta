import { computed, watch } from "vue";

import { useAgentStore } from "@/stores/agent";

// `--brief` files nothing; the lookahead stays within its own command, whose line a backslash may carry on.
const FILES = /\breview reader\b(?!(?:\\\r?\n|[^;&|\n])*--brief)/;

// Each reading the agent files, or a subagent of its: their commands are items too.
export function onReading(filed: () => void): void {
  const agent = useAgentStore();
  const count = computed(() => agent.items.filter((item) => item.kind === "command" && item.result?.ok && FILES.test(item.subject)).length);
  watch(count, (now, before) => now > before && filed());
}
