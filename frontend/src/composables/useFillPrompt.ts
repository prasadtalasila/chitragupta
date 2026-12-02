import { PROMPT_ID } from "@/agent/keys";
import { useAgentStore } from "@/stores/agent";
import { useShellStore } from "@/stores/shell";

import { useShowPane } from "./useShowPane";

// #1337's prompt action: fills the prompt box and never sends; the person reads it and sends it.
export function useFillPrompt(): (block: string, said: string) => Promise<void> {
  const agent = useAgentStore();
  const shell = useShellStore();
  const showPane = useShowPane();
  return async (block, said) => {
    agent.quote(block);
    // Emptied first, so asking twice is said twice.
    shell.said = "";
    await showPane("agent");
    const box = document.activeElement;
    if (box instanceof HTMLTextAreaElement && box.id === PROMPT_ID) box.setSelectionRange(box.value.length, box.value.length);
    shell.said = agent.waiting ? `${said}; answer the agent first` : said;
  };
}
