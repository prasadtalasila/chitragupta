import { ref } from "vue";

import { skillFor } from "@/agent/skill";
import { writeProblem } from "@/api/problems";
import { keepSkeleton } from "@/api/skeleton";
import { useFillPrompt } from "@/composables/useFillPrompt";
import { useShowPane } from "@/composables/useShowPane";
import { useAgentStore } from "@/stores/agent";

export const SAVE_FIRST = "Save first: the agent reads the saved file";

interface Expanding {
  draft(): string;
  // The fingerprint of the saved text the page shows.
  expect(): string | Promise<string>;
  unsaved(): boolean;
  kept(): void;
}

// The author's version is kept before anything is asked for, since the expansion overwrites the draft: with no
// snapshot there is no request. Nothing is sent.
export function useExpand(of: Expanding) {
  const agent = useAgentStore();
  const fill = useFillPrompt();
  const show = useShowPane();
  const busy = ref(false);
  const problem = ref<string | null>(null);

  async function expand(): Promise<void> {
    if (busy.value) return;
    problem.value = of.unsaved() ? `${SAVE_FIRST}.` : null;
    if (problem.value) return;
    busy.value = true;
    const draft = of.draft();
    const request = `Expand the skeleton in ${draft} to a full draft with the ${skillFor("skeleton-expander")} skill.`;
    try {
      await keepSkeleton(draft, await of.expect());
      of.kept();
      // Asked for twice, it is in the box once.
      if (agent.draftText.includes(request)) await show("agent");
      else await fill(request, "Request added to the prompt");
    } catch (error) {
      problem.value = `Your version was not kept, so no request was added. ${writeProblem(error)}`;
    } finally {
      busy.value = false;
    }
  }

  return { busy, problem, expand };
}
