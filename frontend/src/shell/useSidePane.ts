import { computed, nextTick } from "vue";

import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";

import { inDrawer } from "./collapse";
import { SCREENS } from "./screens";

// Opens the screen's folded side pane: in place where it stands beside the main one, else in its drawer.
export function useSidePane() {
  const layout = useLayoutStore();
  const shell = useShellStore();
  const beside = computed(() => !inDrawer(layout));

  async function open(group?: string): Promise<void> {
    if (!beside.value) {
      shell.corpusDrawerOpen = true;
      return;
    }
    const side = SCREENS[layout.screen].side!;
    layout.setCollapsed(side, false);
    await nextTick();
    const pane = document.querySelector<HTMLElement>(`[data-pane="${side}"]`)!;
    const entries = `[data-group="${group}"] :is(a, button)`;
    (pane.querySelector<HTMLElement>(`${entries}[aria-current="page"]`) ?? pane.querySelector<HTMLElement>(entries) ?? pane).focus();
  }

  return { beside, open };
}
