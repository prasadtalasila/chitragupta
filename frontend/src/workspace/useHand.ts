import { computed, getCurrentInstance, ref } from "vue";

import { noticeOf } from "@/agent/problems";
import { getDossierFile } from "@/api/dossierFile";
import { getDraftText } from "@/api/draftText";
import { unsavedFiles } from "@/editor/unsaved";
import { useAgentStore } from "@/stores/agent";

import { genreOf, handRequest, titleOnly, topicOf } from "./prep";

async function fileText(draft: string, name: string): Promise<string> {
  return (await getDossierFile(draft, name)).text;
}

const FILL_FAILED = "The agent writes this draft now, but its request could not be filled in.";

// A title-only draft, or one whose skeleton is planned, is handed over with its request already in the prompt box;
// nothing is sent. `asks`: the page's own request, filled in once the draft is handed over in place of that one.
export function useHand(draft: () => string, planned: () => boolean = () => false, asks?: () => void) {
  const agent = useAgentStore();
  const app = getCurrentInstance()!.appContext.app;
  const problem = ref("");
  const moving = ref(false);
  const unsaved = ref<(string | null)[]>([]);
  const bound = computed(() => agent.holding);
  // From the press to the answer, so that a second press asks for nothing twice.
  const busy = ref(false);

  async function unstarted(found: string): Promise<boolean | null> {
    if (planned()) return true;
    let text: string;
    try {
      text = (await getDraftText(found)).text;
    } catch {
      problem.value = "The agent writes this draft now. Its text could not be read, so no request was added.";
      return null;
    }
    return titleOnly(text);
  }

  async function request(found: string): Promise<string | null> {
    const asSkeleton = planned();
    if (!(await unstarted(found))) return null;
    try {
      const genre = genreOf(await fileText(found, "scope.md"));
      const topic = topicOf(await fileText(found, "steering.md").catch(() => ""));
      return genre && handRequest(found, genre, topic, asSkeleton);
    } catch {
      problem.value = FILL_FAILED;
      return null;
    }
  }

  async function hand(): Promise<void> {
    moving.value = false;
    if (busy.value) return;
    busy.value = true;
    await handOver();
    busy.value = false;
  }

  async function handOver(): Promise<void> {
    const found = draft();
    const refused = await agent.claim(found);
    problem.value = refused ? noticeOf(refused) : "";
    if (refused) return;
    if (asks) return asks();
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

  // Unsaved text comes first: the agent would not see it, and nobody could edit it.
  function handOrAsk(): void {
    unsaved.value = unsavedFiles(draft());
    if (unsaved.value.length) return;
    if (bound.value) moving.value = true;
    else void hand();
  }

  return { hand, handOrAsk, moving, unsaved, bound, busy, problem };
}
