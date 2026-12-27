import { useEventListener } from "@vueuse/core";
import { nextTick, readonly, type Ref, ref, watch, type WatchSource } from "vue";

import { holderOf } from "@/lib/tableBoxes";
import { usePresses } from "@/panes/presses";

import { pressSelected } from "./pointer";

export const EDIT_HERE = "[data-edit-chosen]";
const ANSWERS_ITSELF = "a, button, input, select, textarea, summary, .draft-cite";
// The button's height below 900px and its shadow: it stays whole at the pane's foot.
const FOOT = 48;
// What the button takes beside a text narrower than its pane.
const BESIDE = 112;

interface Place {
  top: number;
  left: number | null;
  heading: boolean;
}

export interface BlockReader {
  scroller(): HTMLElement;
}

export function onWords(event: MouseEvent, root: HTMLElement): boolean {
  return !pressSelected(root) && !(event.target as Element).closest(ANSWERS_ITSELF);
}

// `shows`: once any of these changes, the chosen line may be another text's.
export function useChosenBlock(reader: Ref<BlockReader | null>, offered: Ref<boolean>, shows: WatchSource[], open: (line: number) => void) {
  const presses = usePresses();
  const line = ref<number | null>(null);
  const place = ref<Place>({ top: 0, left: null, heading: false });

  const block = () => reader.value?.scroller().querySelector<HTMLElement>("[data-chosen]") ?? null;
  const focusable = () => block()?.closest<HTMLElement>("[tabindex]:not(.help-table)");

  // One Esc closes one thing: with the focus in a menu, a card or the agent's box it is theirs.
  function mine(target: Node): boolean {
    const text = reader.value!.scroller().closest("[data-read-text]")!;
    return text.contains(target) || target.contains(text);
  }

  function clear(): void {
    if (document.activeElement?.closest(EDIT_HERE)) focusable()?.focus({ preventScroll: true });
    line.value = null;
  }

  function measure(): void {
    if (line.value === null) return;
    const found = block();
    if (!found) return clear();
    const pane = reader.value!.scroller().getBoundingClientRect();
    const box = found.getBoundingClientRect();
    // A hidden pane's sides are all 0, and its choice waits for it.
    if (box.bottom < pane.top || box.top > pane.bottom) return clear();
    place.value = {
      top: Math.max(0, Math.min(box.top, pane.bottom - FOOT) - pane.top),
      left: pane.right - box.right > BESIDE ? box.right - pane.left + 8 : null,
      heading: /^H[1-6]$/.test(found.tagName),
    };
  }

  watch([offered, ...shows], clear);
  watch(
    line,
    async (now, _, cleanup) => {
      if (now === null) return;
      const scroller = reader.value!.scroller();
      const redrawn = new MutationObserver(measure);
      const sized = new ResizeObserver(measure);
      redrawn.observe(scroller, { childList: true, subtree: true });
      sized.observe(scroller);
      scroller.addEventListener("scroll", measure);
      // A figure has its size only once it has loaded.
      scroller.addEventListener("load", measure, true);
      cleanup(() => {
        redrawn.disconnect();
        sized.disconnect();
        scroller.removeEventListener("scroll", measure);
        scroller.removeEventListener("load", measure, true);
      });
      await nextTick();
      measure();
    },
    { flush: "post" },
  );
  useEventListener(document, "keydown", (event: KeyboardEvent) => {
    if (event.key === "Escape" && line.value !== null && !event.defaultPrevented && mine(event.target as Node)) clear();
  });

  function tab(event: KeyboardEvent): void {
    const found = block();
    if (event.key !== "Tab" || event.shiftKey || !found || !holderOf(event.target as HTMLElement).contains(found)) return;
    event.preventDefault();
    event.stopPropagation();
    found.closest("[data-read-text]")!.querySelector<HTMLElement>(EDIT_HERE)!.focus();
  }

  function choose(next: number | null): void {
    if (!offered.value || presses.repeated()) return;
    if (next === null) clear();
    else line.value = next;
  }

  // A second quick press on the text is not a press on the button it brought, nor on the editor this opens.
  function edit(at: number): void {
    if (presses.repeated()) return;
    presses.opened();
    open(at);
  }

  return { line: readonly(line), place: readonly(place), choose, edit, tab, back: () => focusable()!.focus(), began: presses.began, swallow: presses.swallow };
}
