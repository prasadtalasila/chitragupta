import { getCurrentInstance, ref } from "vue";

import { noticeOf } from "@/agent/problems";
import { getDossierFile } from "@/api/dossierFile";
import { getDraftText } from "@/api/draftText";
import { useAgentStore } from "@/stores/agent";

import { genreOf, handRequest, titleOnly, topicOf } from "./prep";

async function fileText(draft: string, name: string): Promise<string> {
  return (await getDossierFile(draft, name)).text;
}

// A title-only draft is handed over with its request already in the prompt box; nothing is sent.
export function useHand(draft: () => string) {
  const agent = useAgentStore();
  const app = getCurrentInstance()!.appContext.app;
  const problem = ref("");

  async function request(found: string): Promise<string | null> {
    try {
      if (!titleOnly((await getDraftText(found)).text)) return null;
      const genre = genreOf(await fileText(found, "scope.md"));
      const topic = topicOf(await fileText(found, "steering.md").catch(() => ""));
      return genre && handRequest(found, genre, topic);
    } catch {
      return null;
    }
  }

  async function hand(): Promise<void> {
    const found = draft();
    const refused = await agent.claim(found);
    problem.value = refused ? noticeOf(refused) : "";
    if (refused) return;
    const block = await request(found);
    if (!block) return;
    // Loaded on first use: it reaches the shell's screens, which the draft page's first paint does not need.
    const { useFillPrompt } = await import("@/composables/useFillPrompt");
    await app.runWithContext(() => useFillPrompt())(block, "Request added to the prompt");
  }

  return { hand, problem };
}
