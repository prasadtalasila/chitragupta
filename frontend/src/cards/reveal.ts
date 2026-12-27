import { useEventListener } from "@vueuse/core";
import { computed, nextTick, type Ref, ref, watch } from "vue";

// Kept clear around a focused control for its focus ring, in px.
const RING = 4;

// The least move that shows `inner` whole within `outer`, or, where it is taller, fills `outer` with it.
function offBy(inner: DOMRect, outer: DOMRect): number {
  const above = inner.top - RING - outer.top;
  const below = inner.bottom + RING - outer.bottom;
  if (above < 0 && below < 0) return Math.max(above, below);
  return above > 0 && below > 0 ? Math.min(above, below) : 0;
}

// How far the wide cards are moved up in their box: with the text's scroll, and by `lift` where that cannot go far
// enough to show what is asked for. Their box must keep no scroll of its own, or every card leaves its line; a scroll
// the browser gives it is handed to the text (`overflow: clip` would refuse it, and scrollIntoView with it). `placed` is called whenever the cards are placed again.
export function useCardScroll(list: Ref<HTMLElement | null>, active: () => boolean, scroller: () => HTMLElement | null) {
  const scrollTop = ref(0);
  const lift = ref(0);
  // The control kept in view while the text is measured, until the person does anything else.
  let held: EventTarget | null = null;
  let pressed = false;

  const box = () => list.value?.parentElement ?? null;

  // By nothing, it still hands `lift` to a text that can now scroll further.
  function moveBy(px: number): void {
    const text = scroller();
    if (!text || !(px || lift.value)) return;
    const wanted = Math.round(scrollTop.value + lift.value + px);
    text.scrollTop = wanted;
    scrollTop.value = text.scrollTop;
    lift.value = wanted - text.scrollTop;
  }

  // The browser reveals only what is below the view: what is above it is outside the box's scroll range.
  function reveal(): void {
    if (active() && held && held === document.activeElement) moveBy(offBy((held as HTMLElement).getBoundingClientRect(), box()!.getBoundingClientRect()));
  }

  // The box has no scroll for a wheel or a finger to turn: they turn the text's, and past its end move the cards alone
  // until the last one shows whole.
  function turn(px: number): void {
    const text = scroller();
    const last = list.value!.lastElementChild;
    if (!active() || !text || !last) return;
    const further = Math.max(0, last.getBoundingClientRect().bottom + RING - box()!.getBoundingClientRect().bottom);
    const now = scrollTop.value + lift.value;
    text.scrollTop = now + px;
    scrollTop.value = text.scrollTop;
    lift.value = Math.max(0, Math.min(now + px, now + further) - text.scrollTop);
  }
  useEventListener(box, "wheel", (event: WheelEvent) => event.ctrlKey || turn(event.deltaY), { passive: true });
  // Null while more than one touches: that is a pinch, and the finger left from it starts anew.
  let finger: number | null = null;
  useEventListener(box, "touchstart", ({ touches }: TouchEvent) => (finger = touches.length > 1 ? null : touches[0]!.clientY), { passive: true });
  useEventListener(box, "touchmove", ({ touches }: TouchEvent) => {
    if (touches.length > 1) return void (finger = null);
    const { clientY } = touches[0]!;
    if (finger !== null) turn(finger - clientY);
    finger = clientY;
  }, { passive: true });

  // Under the text the box scrolls by itself, and it is the same box beside it.
  watch(active, (wide) => {
    lift.value = 0;
    if (wide && list.value) box()!.scrollTop = 0;
  }, { flush: "post" });
  useEventListener(box, "scroll", () => {
    if (!active()) return;
    const by = box()!.scrollTop;
    box()!.scrollTop = 0;
    moveBy(by);
  });
  // A press gives focus before its click: moving the card between the two would lose the click.
  useEventListener(window, ["wheel", "touchstart", "mousedown", "mouseup", "keydown"], (event: Event) => {
    held = null;
    pressed = event.type === "mousedown";
    if (pressed && !box()?.parentElement!.contains(event.target as Node)) lift.value = 0;
  }, { capture: true, passive: true });
  useEventListener(list, "focusin", (event: FocusEvent) => {
    if (pressed) return;
    held = event.target;
    reveal();
  });
  // Not the list's `focusout`: a focused button that is disabled or removed tells the list nothing of where focus goes.
  useEventListener(window, "focusin", (event: FocusEvent) => {
    if (!list.value?.contains(event.target as Node)) lift.value = 0;
  });
  useEventListener(scroller, "scroll", () => {
    const now = scroller()!.scrollTop;
    if (!held && now !== scrollTop.value) lift.value = 0;
    scrollTop.value = now;
  });

  return { shift: computed(() => scrollTop.value + lift.value), placed: () => void nextTick(reveal) };
}
