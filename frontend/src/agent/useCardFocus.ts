import { type Ref, ref, watch } from "vue";

import type { useAgentStore } from "@/stores/agent";

import { announcementOf } from "./card";
import { PROMPT_ID } from "./keys";

type Agent = ReturnType<typeof useAgentStore>;

function focusIsHere(pane: HTMLElement | null): boolean {
  const active = document.activeElement;
  return active === null || active === document.body || Boolean(pane?.contains(active));
}

// A new card takes focus to itself, never to an answer, unless the person is in another pane:
// then it is announced instead. After the last card, focus goes back to the prompt box.
export function useCardFocus(agent: Agent): Ref<string> {
  const announcement = ref("");
  watch(
    () => agent.pending[0]?.seq,
    (seq, previous) => {
      if (seq === undefined && previous === undefined) return;
      const pane = document.querySelector<HTMLElement>('[data-pane="agent"]');
      if (!focusIsHere(pane)) {
        announcement.value = announcementOf(agent.pending[0]);
        return;
      }
      announcement.value = "";
      const target = seq === undefined ? document.getElementById(PROMPT_ID) : pane?.querySelector<HTMLElement>('[role="alertdialog"]');
      target?.focus();
    },
    { flush: "post", immediate: true },
  );
  return announcement;
}
