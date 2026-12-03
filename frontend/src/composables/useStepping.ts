import { nextTick } from "vue";

import { STEP_EVENT } from "@/search/focus";
import type { Pane } from "@/shell/panes";
import { useSearchStore } from "@/stores/search";

const TARGETS: Readonly<Partial<Record<Pane, string>>> = { paper: '[role="feed"]', corpus: '[role="listbox"]' };

// A collapsed command item opens when the current mark is in its output.
async function reveal(pane: Pane): Promise<void> {
  await new Promise((done) => requestAnimationFrame(done));
  const mark = document.querySelector<HTMLElement>(`[data-pane="${pane}"] mark[aria-current="true"]`);
  const details = mark?.closest("details");
  if (details) details.open = true;
  mark?.scrollIntoView({ block: "nearest" });
}

// F3 and Shift+F3, or Enter and Shift+Enter in the search box: the next or previous match of the step pane.
export function useStepping(): (direction: 1 | -1) => boolean {
  const search = useSearchStore();

  async function go(direction: 1 | -1): Promise<void> {
    const inPane = document.activeElement?.closest("[data-pane]")?.getAttribute("data-pane") === search.stepPane;
    // Emptied first, so the same line twice is said twice.
    search.said = "";
    const found = search.step(direction);
    if (found === null) return;
    const target = TARGETS[found.pane];
    if (found.slot !== null && target !== undefined) {
      const detail = { index: found.slot, focus: inPane };
      document.querySelector(`[data-pane="${found.pane}"] ${target}`)?.dispatchEvent(new CustomEvent(STEP_EVENT, { detail }));
    }
    if (found.slot !== null && found.pane !== "corpus") await reveal(found.pane);
    else await nextTick();
    search.said = found.line;
  }

  return (direction) => {
    if (!search.active) return false;
    void go(direction);
    return true;
  };
}
