import { onMounted, onUpdated, type Ref } from "vue";

import { step } from "@/lib/roving";

const ARROWS: Readonly<Record<string, string>> = { ArrowLeft: "ArrowUp", ArrowRight: "ArrowDown", Home: "Home", End: "End" };

// One control of a bar in the tab order, and the arrows move along it. `rests`: where it stands while the focus is elsewhere;
// without it, where the focus last was.
export function useRovingBar(bar: Readonly<Ref<HTMLElement | null>>, selector: string, rests?: (all: HTMLElement[]) => number) {
  let current = 0;
  const all = () => [...(bar.value?.querySelectorAll<HTMLElement>(selector) ?? [])].filter((item) => getComputedStyle(item).visibility !== "hidden");

  function draw(): void {
    const items = all();
    const at = rests && !bar.value?.contains(document.activeElement) ? rests(items) : current;
    current = Math.max(0, Math.min(at, items.length - 1));
    items.forEach((item, index) => (item.tabIndex = index === current ? 0 : -1));
  }

  function onKeydown(event: KeyboardEvent): void {
    const items = all();
    const index = items.indexOf(event.target as HTMLElement);
    const next = index === -1 || !ARROWS[event.key] ? null : step(ARROWS[event.key]!, index, items.length);
    if (next === null) return;
    event.preventDefault();
    current = next;
    draw();
    items[next]!.focus();
  }

  function onFocusin(event: FocusEvent): void {
    const index = all().indexOf(event.target as HTMLElement);
    if (index === -1) return;
    current = index;
    draw();
  }

  onMounted(draw);
  onUpdated(draw);
  return { all, onKeydown, onFocusin };
}
