import { Refusal } from "@/api/client";
import { useAgentStore } from "@/stores/agent";
import { useConnectionStore } from "@/stores/connection";
import { useLayoutStore } from "@/stores/layout";

// Why the agent takes no request from a button now. `asking`: one this page sent has not been answered yet.
export function notReady(asking: boolean): string | null {
  const agent = useAgentStore();
  if (useConnectionStore().link !== "connected" || (agent.view !== "empty" && agent.view !== "conversation")) return "The agent is not connected.";
  if (agent.waiting) return "Answer the agent's question first.";
  return agent.running || agent.sending || asking ? "The agent is busy. Wait for it, or stop it." : null;
}

export function showAgent(): void {
  const layout = useLayoutStore();
  if (layout.tier !== "narrow") layout.setCollapsed("agent", false);
}

// The server let the tab's session go: attach afresh, then ask once more, as a prompt does.
export async function askedOnceMore<T>(ask: () => Promise<T>): Promise<T> {
  try {
    return await ask();
  } catch (error) {
    if (!(error instanceof Refusal) || error.code !== "404") throw error;
    await useAgentStore().attach();
    return ask();
  }
}
