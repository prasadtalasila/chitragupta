import { nextTick } from "vue";

import { inSearchBar, STEP_EVENT } from "@/search/focus";
import { useMarksStore } from "@/stores/marks";
import { useShellStore } from "@/stores/shell";

// The reader's own pane, or the details popup while a paper is read in it.
const PANE = ':is([data-pane="paper"], [data-reading])';

// F3 and Shift+F3: the next or previous marked word of the open paper.
export function useStepping(): (direction: 1 | -1) => boolean {
  const marks = useMarksStore();
  const shell = useShellStore();

  async function go(direction: 1 | -1): Promise<void> {
    const inPane = Boolean(document.activeElement?.closest(PANE)) && !inSearchBar(document.activeElement);
    // Emptied first, so the same line twice is said twice.
    shell.said = "";
    const found = marks.step(direction)!;
    if (found.slot === null) await nextTick();
    else {
      const detail = { index: found.slot, focus: inPane };
      document.querySelector(`${PANE} [role="feed"]`)?.dispatchEvent(new CustomEvent(STEP_EVENT, { detail }));
      await new Promise((done) => requestAnimationFrame(done));
      document.querySelector(`${PANE} mark[aria-current="true"]`)?.scrollIntoView({ block: "nearest" });
    }
    shell.said = found.line;
  }

  return (direction) => {
    if (!marks.active) return false;
    void go(direction);
    return true;
  };
}
