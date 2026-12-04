import { restoreMoves } from "@/layout/restore";
import { useLayoutStore } from "@/stores/layout";

export interface FarRestore {
  layout(sizes: number[]): void;
  drag(handle: HTMLElement, dragging: boolean): void;
}

// Reka 2.12 takes width from a panel beyond a dragged handle's neighbours (fact X1), and a pointer drag cannot be
// pinned like the keyboard, so the panels beyond are put back when the drag ends. Sizes come from Reka's layout
// event, in each panel's unit: the drawn widths are rounded to three figures.
export function useFarRestore(flex: () => string, resize: (id: string, px: number, group: number) => void): FarRestore {
  const layout = useLayoutStore();
  let sizes: number[] = [];
  let start: number[] = [];

  function inPx(ids: string[], group: number): number[] {
    return sizes.map((size, panel) => (ids[panel] === flex() ? (size * group) / 100 : size));
  }

  return {
    layout(next) {
      sizes = next;
    },
    drag(handle, dragging) {
      const group = handle.parentElement!.getBoundingClientRect().width;
      const ids = [...handle.parentElement!.children].filter((element) => element.hasAttribute("data-panel")).map((panel) => panel.id);
      if (dragging) {
        start = inPx(ids, group);
        layout.holdYield(true);
        return;
      }
      const moves = restoreMoves(start, inPx(ids, group), ids.indexOf(handle.previousElementSibling!.id));
      // Reka's report of these moves is saved only while a handle is in use, and the pointer has already gone up.
      layout.handle(true);
      for (const move of moves) resize(ids[move.panel]!, move.px, group);
      layout.handle(false);
      layout.holdYield(false);
    },
  };
}
