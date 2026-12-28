import { useResizeObserver } from "@vueuse/core";
import type { Ref } from "vue";

const BOX = ".help-table";
const REACHED = { tabindex: "0", role: "region", "aria-label": "Table" };

// Inside a block, a box takes the focus a press on its table would give the block.
export const holderOf = (target: HTMLElement): HTMLElement => (target.matches(BOX) ? target.parentElement! : target);

// A box whose table fits is no Tab stop and no landmark. One that holds the focus keeps it.
export function useTableBoxes(root: Ref<HTMLElement | null>): () => void {
  function reach(): void {
    for (const box of root.value!.querySelectorAll<HTMLElement>(BOX)) {
      const wide = box.scrollWidth > box.clientWidth || box === document.activeElement;
      for (const [name, value] of Object.entries(REACHED)) {
        if (wide) box.setAttribute(name, value);
        else box.removeAttribute(name);
      }
    }
  }
  useResizeObserver(root, reach);
  return reach;
}
