import { computed, getCurrentInstance, ref } from "vue";

import { noticeOf } from "@/agent/problems";
import { getDossierFile } from "@/api/dossierFile";
import { getDraftText } from "@/api/draftText";
import { useAgentStore } from "@/stores/agent";

import { genreOf, handRequest, titleOnly, topicOf } from "./prep";

async function fileText(draft: string, name: string): Promise<string> {
  return (await getDossierFile(draft, name)).text;
}

const FILL_FAILED = "The agent writes this draft now, but its request could not be filled in.";

// A title-only draft is handed over with its request already in the prompt box; nothing is sent.
export function useHand(draft: () => string) {
  const agent = useAgentStore();
  const app = getCurrentInstance()!.appContext.app;
  const problem = ref("");
  const moving = ref(false);
  const bound = computed(() => agent.session?.binding?.draft ?? null);

  async function request(found: string): Promise<string | null> {
    let text: string;
    try {
      text = (await getDraftText(found)).text;
    } catch {
      problem.value = "The agent writes this draft now. Its text could not be read, so no request was added.";
      return null;
    }
    if (!titleOnly(text)) return null;
    try {
      const genre = genreOf(await fileText(found, "scope.md"));
      const topic = topicOf(await fileText(found, "steering.md").catch(() => ""));
      return genre && handRequest(found, genre, topic);
    } catch {
      problem.value = FILL_FAILED;
      return null;
    }
  }

  async function hand(): Promise<void> {
    moving.value = false;
    const found = draft();
    const refused = await agent.claim(found);
    problem.value = refused ? noticeOf(refused) : "";
    if (refused) return;
    const block = await request(found);
    if (!block) return;
    try {
      // Loaded on first use: it reaches the shell's screens, which the draft page's first paint does not need.
      const { useFillPrompt } = await import("@/composables/useFillPrompt");
      await app.runWithContext(() => useFillPrompt())(block, "Request added to the prompt");
    } catch {
      problem.value = FILL_FAILED;
    }
  }

  function handOrAsk(): void {
    if (bound.value) moving.value = true;
    else void hand();
  }

  return { hand, handOrAsk, moving, bound, problem };
}
