import type { Action } from "@/keys/shortcuts";
import type { useAgentStore } from "@/stores/agent";

export const PROMPT_ID = "agent-prompt";

type Agent = ReturnType<typeof useAgentStore>;

// Stop works from anywhere while a turn or a background subagent runs; sending and recall only from the prompt box.
export function agentKey(action: Action, agent: Agent, active: Element | null): boolean {
  if (action === "stop") {
    const stoppable = agent.running || agent.background;
    if (stoppable) void agent.stop();
    return stoppable;
  }
  if (active?.id !== PROMPT_ID) return false;
  if (action === "send") {
    void agent.send();
    return true;
  }
  if (action !== "recall" || agent.draftText !== "") return false;
  agent.recall();
  return true;
}
