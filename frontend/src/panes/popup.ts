import { inject, type InjectionKey, onBeforeUnmount, onMounted, type Ref, watch } from "vue";

// The open popup's element, for the view behind it; null while it is closed, or covers the whole view.
export const POPUP: InjectionKey<Readonly<Ref<HTMLElement | null>>> = Symbol("popup");

export interface Box {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
}

export interface Shift {
  x: number;
  y: number;
}

const GAP = 8;
const NOWHERE: Box = { x1: Infinity, y1: Infinity, x2: Infinity, y2: Infinity };

// How far a span must move to lie within another at least as long.
function within(from: number, to: number, start: number, end: number): number {
  return Math.max(0, start - from) + Math.min(0, end - to);
}

// The least move that puts `box` in `view` and out from under `popup`; null where there is no room.
export function leastShift(box: Box, popup: Box, view: Box): Shift | null {
  if (box.x2 - box.x1 > view.x2 - view.x1 || box.y2 - box.y1 > view.y2 - view.y1) return null;
  const into = { x: within(box.x1, box.x2, view.x1, view.x2), y: within(box.y1, box.y2, view.y1, view.y2) };
  const [x1, x2, y1, y2] = [box.x1 + into.x, box.x2 + into.x, box.y1 + into.y, box.y2 + into.y];
  if (x2 <= popup.x1 || x1 >= popup.x2 || y2 <= popup.y1 || y1 >= popup.y2) return into;
  const across = [popup.x1 - GAP - x2, popup.x2 + GAP - x1].filter((by) => x1 + by >= view.x1 && x2 + by <= view.x2);
  const down = [popup.y1 - GAP - y2, popup.y2 + GAP - y1].filter((by) => y1 + by >= view.y1 && y2 + by <= view.y2);
  const moves = [...across.map((x) => ({ x, y: 0 })), ...down.map((y) => ({ x: 0, y }))].sort((a, b) => Math.abs(a.x + a.y) - Math.abs(b.x + b.y));
  return moves.length ? { x: into.x + moves[0]!.x, y: into.y + moves[0]!.y } : null;
}

function boxOf(element: Element, from: DOMRect): Box {
  const { left, top, right, bottom } = element.getBoundingClientRect();
  return { x1: left - from.left, y1: top - from.top, x2: right - from.left, y2: bottom - from.top };
}

// Keeps what is chosen on a canvas in sight, also while the popup opens over it, grows or moves. `boxes` gives the chosen
// node's box in the canvas's own pixels, the one with its name first: the next is tried where that has no room.
export function useClearOfPopup(host: Readonly<Ref<HTMLElement | null>>, boxes: () => Box[], pan: (by: Shift) => void): () => void {
  const popup = inject(POPUP)!;

  function shift(): Shift | null {
    const from = host.value!.getBoundingClientRect();
    const [canvas, seen] = [host.value!, host.value!.closest("[data-popup-view]")!].map((element) => boxOf(element, from)) as [Box, Box];
    const over = popup.value === null ? NOWHERE : boxOf(popup.value, from);
    const view = { x1: Math.max(canvas.x1, seen.x1), y1: Math.max(canvas.y1, seen.y1), x2: Math.min(canvas.x2, seen.x2), y2: Math.min(canvas.y2, seen.y2) };
    return boxes().map((box) => leastShift(box, over, view)).find((found) => found !== null) ?? null;
  }

  function clear(): void {
    if (host.value === null || !boxes().length) return;
    let by = shift();
    if (by === null) {
      // On a short screen the toolbar leaves the canvas too little room above the popup, so it is scrolled away.
      const scroller = host.value.closest("[data-popup-view]")!;
      scroller.scrollTop += host.value.getBoundingClientRect().top - scroller.getBoundingClientRect().top;
      by = shift();
    }
    if (by && (by.x || by.y)) pan(by);
  }

  const observer = new ResizeObserver(clear);
  onMounted(() => observer.observe(host.value!));
  watch(
    popup,
    (now, before) => {
      if (before) observer.unobserve(before);
      if (now) observer.observe(now);
    },
    { immediate: true },
  );
  onBeforeUnmount(() => observer.disconnect());
  return clear;
}
