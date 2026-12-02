import { PROMPT_ID } from "@/agent/keys";
import type { PaperPayload } from "@/api/generated/api/paper";
import { askBlock } from "@/paper/ask";
import { useAgentStore } from "@/stores/agent";
import { useShellStore } from "@/stores/shell";

import { useShowPane } from "./useShowPane";

// Fills the prompt box and never sends: the person adds the question and sends it.
export function useAskAgent(): (payload: PaperPayload, index: number) => Promise<void> {
  const agent = useAgentStore();
  const shell = useShellStore();
  const showPane = useShowPane();
  return async (payload, index) => {
    agent.quote(askBlock(payload, index));
    // Emptied first, so asking twice is said twice.
    shell.said = "";
    await showPane("agent");
    const box = document.activeElement;
    if (box instanceof HTMLTextAreaElement && box.id === PROMPT_ID) box.setSelectionRange(box.value.length, box.value.length);
    shell.said = agent.waiting ? "Passage added to the prompt; answer the agent first" : "Passage added to the prompt";
  };
}
